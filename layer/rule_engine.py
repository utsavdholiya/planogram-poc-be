ZONE_TYPE_RANK = {'hero': 1, 'aisle': 2, 'back': 3}


def decide_placements(zones, skus, derived_params, config):
    p = derived_params['scoring_params']
    conv_rates = derived_params['conversion_rates']
    seasonal = derived_params['seasonal_boosts']
    co_purch = derived_params['co_purchase_frequency']
    season = config['season']
    objective = config['business_objective']
    priority_skus = set(config.get('priority_skus', []))
    campaign = config.get('campaign', '') or ''

    sorted_zones = sorted(zones, key=lambda z: ZONE_TYPE_RANK.get(z['zone_type'], 99))
    zone_map = {z['zone_id']: z for z in zones}
    hero_zones = [z for z in sorted_zones if z['zone_type'] == 'hero']
    aisle_zones = [z for z in sorted_zones if z['zone_type'] == 'aisle']
    back_zones = [z for z in sorted_zones if z['zone_type'] == 'back']

    layout = {z['zone_id']: [] for z in zones}
    zone_used = {z['zone_id']: 0 for z in zones}
    skipped_skus = []

    # ── Step 1: Score each SKU individually ──────────────────────────────────
    sku_scores = []
    for sku in skus:
        cat = sku['cat_id']
        conv = conv_rates.get(cat, p['avg_conversion_rate'])
        margin_pct = float(sku.get('margin_pct', 0))
        boost = seasonal.get(cat, {}).get(season, 1.0)
        floor = int(sku.get('floor_space', 100))
        is_hero_display = sku.get('display_type') == 'hero'
        is_premium = sku.get('price_tier') == 'premium'
        is_budget = sku.get('price_tier') == 'budget'
        has_campaign = bool(campaign and sku.get('campaign_tag') == campaign)
        is_priority = sku['sku_id'] in priority_skus
        is_high_margin = margin_pct > p.get('high_margin_threshold', 20)
        is_low_margin = margin_pct < p.get('low_margin_threshold', 12)
        is_hot_season = boost >= 1.3
        is_cold_season = boost <= 0.7

        # Base score from objective
        if objective == 'maximise_conversion':
            base = conv * boost * 10000
        elif objective == 'maximise_margin':
            base = margin_pct * boost * 100
        else:
            base = (conv * 5000 + margin_pct * 50) * boost

        # Ensure base is at least 1 to avoid zero-multiply issues
        base = max(base, 1)

        # Additive bonuses/penalties (multiplied by base for proportional impact)
        score = base
        tags = []

        # Campaign match → STRONGEST signal
        if has_campaign:
            score += base * 1.0
            tags.append('campaign_match')

        # User priority → very strong signal
        if is_priority:
            score += base * 0.8
            tags.append('user_priority')

        # Hero display + hot season → strong signal
        if is_hero_display and is_hot_season:
            score += base * 0.6
            tags.append('hero_seasonal_star')
        elif is_hero_display:
            score += base * 0.3
            tags.append('hero_display')

        # Premium tier
        if is_premium:
            score += base * 0.2
            tags.append('premium_tier')

        # High margin
        if is_high_margin:
            score += base * 0.15
            tags.append('high_margin')

        # Hot season (not already counted in hero_seasonal_star)
        if is_hot_season and 'hero_seasonal_star' not in tags:
            score += base * 0.25
            tags.append('seasonal_hot')

        # Budget tier → push to back
        if is_budget:
            score -= base * 0.4
            tags.append('budget_tier')

        # Low margin → push to back
        if is_low_margin:
            score -= base * 0.2
            tags.append('low_margin')

        # Cold season → push to back
        if is_cold_season:
            score -= base * 0.25
            tags.append('low_season')

        # Determine ideal zone type for this SKU
        if has_campaign or is_priority:
            ideal = 'hero'
        elif is_hero_display and (is_premium or is_hot_season):
            ideal = 'hero'
        elif is_budget and is_low_margin:
            ideal = 'back'
        elif is_budget or is_cold_season:
            ideal = 'back'
        elif is_hero_display or is_premium or is_high_margin:
            ideal = 'aisle'
        else:
            ideal = 'aisle'

        sku_scores.append({
            'sku': sku,
            'score': round(score, 2),
            'floor': floor,
            'tags': tags,
            'ideal': ideal,
            'conv': conv,
            'margin': margin_pct,
            'boost': boost,
        })

    # Sort: highest score first
    sku_scores.sort(key=lambda x: x['score'], reverse=True)

    # ── Step 2: Build adjacency groups ───────────────────────────────────────
    adj_groups = {}
    group_id = 0
    for pair, data in sorted(co_purch.items(), key=lambda x: x[1]['frequency'], reverse=True):
        if not data.get('should_be_adjacent'):
            continue
        cat_a, cat_b = data['category_a'], data['category_b']
        ga = adj_groups.get(cat_a)
        gb = adj_groups.get(cat_b)
        if ga is not None and gb is not None:
            if ga != gb:
                for k, v in list(adj_groups.items()):
                    if v == gb:
                        adj_groups[k] = ga
        elif ga is not None:
            adj_groups[cat_b] = ga
        elif gb is not None:
            adj_groups[cat_a] = gb
        else:
            adj_groups[cat_a] = group_id
            adj_groups[cat_b] = group_id
            group_id += 1

    group_zone = {}

    # ── Step 3: Place SKUs one by one (highest score first) ──────────────────
    def remaining(zone_id):
        return int(zone_map[zone_id]['sq_ft']) - zone_used[zone_id]

    def fits(zone_id, floor_space):
        return remaining(zone_id) >= floor_space

    def find_zone(candidates, floor_space):
        """Find first zone from candidates that has capacity."""
        for z in candidates:
            if fits(z['zone_id'], floor_space):
                return z['zone_id']
        return None

    for entry in sku_scores:
        sku = entry['sku']
        cat = sku['cat_id']
        floor = entry['floor']
        ideal = entry['ideal']
        tags = entry['tags']

        zone_id = None

        # Priority 1: Campaign/priority SKUs MUST try hero first
        if 'campaign_match' in tags or 'user_priority' in tags:
            zone_id = find_zone(hero_zones, floor)

        # Priority 2: If SKU has adjacency group already placed, try that zone
        if zone_id is None:
            grp = adj_groups.get(cat)
            if grp is not None and grp in group_zone:
                preferred = group_zone[grp]
                if fits(preferred, floor):
                    zone_id = preferred

        # Priority 3: Try ideal zone type
        if zone_id is None:
            if ideal == 'hero':
                zone_id = find_zone(hero_zones, floor) or \
                          find_zone(aisle_zones, floor) or \
                          find_zone(back_zones, floor)
            elif ideal == 'back':
                zone_id = find_zone(back_zones, floor) or \
                          find_zone(aisle_zones, floor) or \
                          find_zone(hero_zones, floor)
            else:
                zone_id = find_zone(aisle_zones, floor) or \
                          find_zone(hero_zones, floor) or \
                          find_zone(back_zones, floor)

        # Priority 4: No zone has enough room — skip this SKU
        if zone_id is None:
            skipped_skus.append({
                'sku_id': sku['sku_id'],
                'sku_name': sku.get('sku_name', sku['sku_id']),
                'floor_space': floor,
                'reason': 'No zone has enough remaining space',
            })
            continue

        layout[zone_id].append(sku['sku_id'])
        zone_used[zone_id] += floor

        # Track adjacency group assignment
        grp = adj_groups.get(cat)
        if grp is not None and grp not in group_zone:
            group_zone[grp] = zone_id

    # ── Step 4: Build placement reasons ──────────────────────────────────────
    sku_map = {s['sku_id']: s for s in skus}
    score_map = {e['sku']['sku_id']: e for e in sku_scores}
    reasons = {}

    for zone_id, sku_ids in layout.items():
        zone = zone_map.get(zone_id, {})
        for sku_id in sku_ids:
            sku = sku_map.get(sku_id, {})
            entry = score_map.get(sku_id, {})
            conv = conv_rates.get(sku.get('cat_id', ''), p['avg_conversion_rate'])
            boost = seasonal.get(sku.get('cat_id', ''), {}).get(season, 1.0)
            reasons[sku_id] = {
                'zone_id': zone_id,
                'zone_name': zone.get('zone_name'),
                'zone_type': zone.get('zone_type'),
                'conv_rate': conv,
                'conv_rate_pct': round(conv * 100, 2),
                'avg_conv_rate_pct': round(p['avg_conversion_rate'] * 100, 2),
                'seasonal_boost': boost,
                'season': season,
                'margin_pct': sku.get('margin_pct'),
                'avg_margin_pct': p['avg_margin_pct'],
                'price_tier': sku.get('price_tier'),
                'display_type': sku.get('display_type'),
                'is_hero_zone': zone.get('zone_type') == 'hero',
                'placement_score': entry.get('score', 0),
                'placement_tags': entry.get('tags', []),
                'ideal_zone_type': entry.get('ideal', 'aisle'),
                'co_purchase_pairs': [
                    f"{d['category_b']} ({d['frequency_pct']}%)"
                    for pair, d in co_purch.items()
                    if sku.get('cat_id', '') in pair and d['should_be_adjacent']
                ],
                'priority_score': entry.get('score', 0)
            }

    return {'layout': layout, 'placement_reasons': reasons, 'skipped_skus': skipped_skus}
