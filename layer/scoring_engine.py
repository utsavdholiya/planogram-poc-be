ZONE_TYPE_RANK = {'hero': 1, 'aisle': 2, 'back': 3}


def score_layout(layout, zones, skus, derived_params, config):
    p = derived_params['scoring_params']
    coP = derived_params['co_purchase_frequency']
    seasonal = derived_params['seasonal_boosts']
    conv_rates = derived_params['conversion_rates']
    adj_rules = derived_params['adjacency_rules']

    conv = float(p['base_conv_score'])
    margin = float(p['base_margin_score'])
    exp = float(p['base_exp_score'])

    sku_map = {s['sku_id']: s for s in skus}
    zone_map = {z['zone_id']: z for z in zones}
    trace = []

    for zone_id, sku_ids in layout.items():
        zone = zone_map.get(zone_id)
        if not zone:
            continue
        zone_skus = [sku_map[sid] for sid in sku_ids if sid in sku_map]
        is_hero = zone['zone_type'] == 'hero'
        is_aisle = zone['zone_type'] == 'aisle'
        zone_sqft = int(zone['sq_ft'])
        max_skus = max(1, round(zone_sqft / p['avg_sku_footprint']))

        for sku in zone_skus:
            cat_conv = conv_rates.get(sku['cat_id'], p['avg_conversion_rate'])
            season_boost = seasonal.get(sku['cat_id'], {}).get(config['season'], 1.0)
            season_bonus = p['seasonal_conv_bonuses'].get(
                sku['cat_id'], {}
            ).get(config['season'], 0)
            sku_margin = float(sku.get('margin_pct', 0))

            # ── CONVERSION rules ─────────────────────────────────────
            if is_hero:
                # Hero display SKU with above-avg conversion in hero zone
                cb = round((cat_conv / max(p['avg_conversion_rate'], 0.0001) - 1) * 15)
                if sku.get('display_type') == 'hero' and cb > 0:
                    conv += cb
                    trace.append({
                        'rule': 'hero_sku_at_hero_zone',
                        'sku': sku['sku_id'],
                        'delta': f'+{cb}',
                        'dim': 'conv',
                        'data': f"conv {round(cat_conv * 100, 2)}% vs avg {round(p['avg_conversion_rate'] * 100, 2)}%"
                    })

                # Campaign SKU at hero zone
                if sku.get('campaign_tag') and sku.get('campaign_tag') == config.get('campaign'):
                    b = max(3, round(season_bonus * 1.5))
                    conv += b
                    trace.append({
                        'rule': 'campaign_at_hero',
                        'sku': sku['sku_id'],
                        'delta': f'+{b}',
                        'dim': 'conv',
                        'data': f"campaign={sku.get('campaign_tag')}, season_bonus={season_bonus}"
                    })

                # Priority SKU at hero zone
                if sku['sku_id'] in config.get('priority_skus', []):
                    pb = round(p['hero_conv_bonus'] * 0.8)
                    conv += pb
                    trace.append({
                        'rule': 'priority_sku_at_hero',
                        'sku': sku['sku_id'],
                        'delta': f'+{pb}',
                        'dim': 'conv',
                        'data': 'manually tagged as priority'
                    })

                # Budget tier in hero → penalise conversion
                if sku.get('price_tier') == 'budget':
                    bp = -round(p['hero_conv_bonus'] * 0.3)
                    conv += bp
                    trace.append({
                        'rule': 'budget_tier_at_hero',
                        'sku': sku['sku_id'],
                        'delta': str(bp),
                        'dim': 'conv',
                        'data': 'budget tier in hero zone hurts conversion'
                    })

            # Seasonal rules (hero zone only)
            if is_hero and season_boost >= 1.3:
                sb = round(season_boost * 6)
                conv += sb
                trace.append({
                    'rule': 'high_season_at_hero',
                    'sku': sku['sku_id'],
                    'delta': f'+{sb}',
                    'dim': 'conv',
                    'data': f"boost {season_boost}x in {config['season']}"
                })
            elif is_hero and season_boost <= 0.7:
                sb = -round((1 - season_boost) * 12)
                conv += sb
                trace.append({
                    'rule': 'low_season_at_hero',
                    'sku': sku['sku_id'],
                    'delta': str(sb),
                    'dim': 'conv',
                    'data': f"boost {season_boost}x in {config['season']} — off season"
                })

            # ── MARGIN rules ─────────────────────────────────────────
            if is_hero and sku_margin > p['high_margin_threshold']:
                mb = round(
                    (sku_margin - p['avg_margin_pct'])
                    / max(p['avg_margin_pct'], 1) * 20
                )
                margin += mb
                trace.append({
                    'rule': 'high_margin_at_hero',
                    'sku': sku['sku_id'],
                    'delta': f'+{mb}',
                    'dim': 'margin',
                    'data': f"margin {sku_margin}% > threshold {p['high_margin_threshold']}%"
                })

            if is_hero and sku_margin < p['low_margin_threshold']:
                mp = -round(
                    (p['avg_margin_pct'] - sku_margin)
                    / max(p['avg_margin_pct'], 1) * 25
                )
                margin += mp
                trace.append({
                    'rule': 'low_margin_at_hero',
                    'sku': sku['sku_id'],
                    'delta': str(mp),
                    'dim': 'margin',
                    'data': f"margin {sku_margin}% < threshold {p['low_margin_threshold']}%"
                })

            # High margin in aisle → small bonus
            if is_aisle and sku_margin > p['high_margin_threshold']:
                mb = round(
                    (sku_margin - p['avg_margin_pct'])
                    / max(p['avg_margin_pct'], 1) * 8
                )
                margin += mb
                trace.append({
                    'rule': 'high_margin_at_aisle',
                    'sku': sku['sku_id'],
                    'delta': f'+{mb}',
                    'dim': 'margin',
                    'data': f"margin {sku_margin}% in aisle — good placement"
                })

        # ── CX FLOW / EXPERIENCE rules ───────────────────────────────
        # Zone overcrowding
        used_sqft = sum(int(sku_map.get(sid, {}).get('floor_space', 0)) for sid in sku_ids)
        if used_sqft > zone_sqft:
            overflow_pct = round((used_sqft - zone_sqft) / zone_sqft * 100)
            ep = -round(overflow_pct * 0.3)
            exp += ep
            trace.append({
                'rule': 'zone_overcrowded',
                'zone': zone_id,
                'delta': str(ep),
                'dim': 'exp',
                'data': f"{used_sqft}/{zone_sqft} sq ft ({overflow_pct}% over capacity)"
            })
        elif len(zone_skus) > max_skus:
            overflow = len(zone_skus) - max_skus
            ep = -(overflow * 2)
            exp += ep
            trace.append({
                'rule': 'zone_crowded',
                'zone': zone_id,
                'delta': str(ep),
                'dim': 'exp',
                'data': f"{len(zone_skus)} SKUs vs ideal {max_skus} for {zone_sqft}sqft"
            })

        # Empty zone → wasted space penalty
        if len(zone_skus) == 0:
            exp -= 3
            trace.append({
                'rule': 'zone_empty',
                'zone': zone_id,
                'delta': '-3',
                'dim': 'exp',
                'data': f"{zone.get('zone_name')} has no SKUs — wasted retail space"
            })

    # ── Adjacency rules ──────────────────────────────────────────────────
    for rule in adj_rules:
        if not rule.get('enabled'):
            continue
        cat_ids = rule['categories']
        zones_with = set(
            zid for zid, sids in layout.items()
            if any(sku_map.get(sid, {}).get('cat_id') in cat_ids for sid in sids)
        )
        pair_key = '|'.join(sorted(cat_ids[:2]))
        real_freq = coP.get(pair_key, {}).get('frequency', 0)
        bonus = max(2, round(real_freq * 50))
        penalty = -max(1, round(bonus * 0.5))
        if len(zones_with) == 1:
            exp += bonus
            trace.append({
                'rule': 'adjacency_satisfied',
                'pair': pair_key,
                'delta': f'+{bonus}',
                'dim': 'exp',
                'data': f"co_purchase={round(real_freq * 100, 1)}% — same zone"
            })
        elif len(zones_with) > 1:
            exp += penalty
            trace.append({
                'rule': 'adjacency_violated',
                'pair': pair_key,
                'delta': str(penalty),
                'dim': 'exp',
                'data': f"co_purchase={round(real_freq * 100, 1)}% — split across zones"
            })

    clamp = lambda v: min(100, max(0, round(v)))
    conv = clamp(conv)
    margin = clamp(margin)
    exp = clamp(exp)

    WEIGHTS = {
        'maximise_conversion': {'conv': 0.65, 'margin': 0.20, 'exp': 0.15},
        'maximise_margin': {'conv': 0.20, 'margin': 0.55, 'exp': 0.25},
        'balanced': {'conv': 0.40, 'margin': 0.35, 'exp': 0.25}
    }
    w = WEIGHTS.get(config['business_objective'], WEIGHTS['balanced'])
    overall = clamp(conv * w['conv'] + margin * w['margin'] + exp * w['exp'])

    return {
        'overall': overall,
        'conversion': conv,
        'margin': margin,
        'experience': exp,
        'score_trace': trace,
        'weights_used': w,
        'scoring_criteria': {
            'objective': config['business_objective'],
            'season': config['season'],
            'base_conv_score': p['base_conv_score'],
            'avg_conv_rate_pct': round(p['avg_conversion_rate'] * 100, 3),
            'avg_margin_pct': p['avg_margin_pct'],
            'high_margin_threshold': p['high_margin_threshold'],
            'low_margin_threshold': p['low_margin_threshold'],
            'avg_sku_footprint': p['avg_sku_footprint'],
            'hero_conv_bonus': p['hero_conv_bonus'],
            'bills_analysed': p['total_bills_analysed'],
            'date_range': p['date_range'],
            'note': 'All thresholds derived from real POS data. Recalculated on every request.'
        }
    }
