ZONE_TYPE_RANK = {'hero': 1, 'aisle': 2, 'back': 3}


def decide_placements(zones, skus, derived_params, config):
    p = derived_params['scoring_params']
    conv_rates = derived_params['conversion_rates']
    seasonal = derived_params['seasonal_boosts']
    co_purch = derived_params['co_purchase_frequency']
    season = config['season']
    objective = config['business_objective']

    cat_skus = {}
    for sku in skus:
        cat_skus.setdefault(sku['cat_id'], []).append(sku)

    # Step 1 — Priority score per category
    cat_scores = {}
    for cat_id, cat_sku_list in cat_skus.items():
        conv = conv_rates.get(cat_id, p['avg_conversion_rate'])
        boost = seasonal.get(cat_id, {}).get(season, 1.0)
        avg_margin = sum(float(s['margin_pct']) for s in cat_sku_list) / len(cat_sku_list)
        total_space = sum(int(s['floor_space']) for s in cat_sku_list)
        if objective == 'maximise_conversion':
            priority = conv * boost * 10000
        elif objective == 'maximise_margin':
            priority = avg_margin * boost * 100
        else:
            priority = (conv * 6000 + avg_margin * 0.4 * 100) * boost
        cat_scores[cat_id] = {
            'priority': round(priority, 4),
            'conv_rate': conv,
            'boost': boost,
            'avg_margin': avg_margin,
            'total_space': total_space
        }

    # Step 2 — Group must-be-adjacent
    must_together = []
    for pair, data in sorted(co_purch.items(), key=lambda x: x[1]['frequency'], reverse=True):
        if not data['should_be_adjacent']:
            continue
        cat_a, cat_b = data['category_a'], data['category_b']
        merged = False
        for group in must_together:
            if cat_a in group or cat_b in group:
                group.update([cat_a, cat_b])
                merged = True
                break
        if not merged:
            must_together.append({cat_a, cat_b})

    # Step 3 — Sort zones, assign groups
    sorted_zones = sorted(zones, key=lambda z: ZONE_TYPE_RANK.get(z['zone_type'], 99))
    layout = {z['zone_id']: [] for z in zones}
    zone_used = {z['zone_id']: 0 for z in zones}
    assigned = set()

    def assign(cat_id, zone_id):
        for sku in cat_skus.get(cat_id, []):
            layout[zone_id].append(sku['sku_id'])
            zone_used[zone_id] += int(sku['floor_space'])
        assigned.add(cat_id)

    def best_zone(required):
        for z in sorted_zones:
            if int(z['sq_ft']) - zone_used[z['zone_id']] >= required:
                return z['zone_id']
        return sorted_zones[-1]['zone_id']

    for group in must_together:
        need = sum(cat_scores.get(c, {}).get('total_space', 200) for c in group)
        z = best_zone(need)
        for cat in group:
            if cat not in assigned:
                assign(cat, z)

    # Step 4 — Remaining by priority
    for cat_id in sorted(
        [c for c in cat_skus if c not in assigned],
        key=lambda c: cat_scores.get(c, {}).get('priority', 0),
        reverse=True
    ):
        assign(cat_id, best_zone(cat_scores[cat_id]['total_space']))

    # Step 5 — Placement reasons
    sku_map = {s['sku_id']: s for s in skus}
    zone_map = {z['zone_id']: z for z in zones}
    reasons = {}
    for zone_id, sku_ids in layout.items():
        zone = zone_map.get(zone_id, {})
        for sku_id in sku_ids:
            sku = sku_map.get(sku_id, {})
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
                'is_hero_zone': zone.get('zone_type') == 'hero',
                'co_purchase_pairs': [
                    f"{d['category_b']} ({d['frequency_pct']}%)"
                    for pair, d in co_purch.items()
                    if sku.get('cat_id', '') in pair and d['should_be_adjacent']
                ],
                'priority_score': round(
                    cat_scores.get(sku.get('cat_id', ''), {}).get('priority', 0), 2
                )
            }

    return {'layout': layout, 'placement_reasons': reasons}
