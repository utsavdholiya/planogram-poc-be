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
    brand = float(p['base_brand_score'])

    sku_map = {s['sku_id']: s for s in skus}
    zone_map = {z['zone_id']: z for z in zones}
    trace = []

    for zone_id, sku_ids in layout.items():
        zone = zone_map.get(zone_id)
        if not zone:
            continue
        zone_skus = [sku_map[sid] for sid in sku_ids if sid in sku_map]
        is_hero = zone['zone_type'] == 'hero'
        max_skus = max(1, round(int(zone['sq_ft']) / p['avg_sku_footprint']))

        for sku in zone_skus:
            cat_conv = conv_rates.get(sku['cat_id'], p['avg_conversion_rate'])
            season_boost = seasonal.get(sku['cat_id'], {}).get(config['season'], 1.0)
            season_bonus = p['seasonal_conv_bonuses'].get(
                sku['cat_id'], {}
            ).get(config['season'], 0)

            if is_hero:
                cb = round((cat_conv / p['avg_conversion_rate'] - 1) * 15)
                if sku['display_type'] == 'hero' and cb > 0:
                    conv += cb
                    trace.append({
                        'rule': 'hero_sku_at_hero_zone',
                        'sku': sku['sku_id'],
                        'delta': f'+{cb}',
                        'dim': 'conv',
                        'data': f"conv {round(cat_conv * 100, 2)}% vs avg {round(p['avg_conversion_rate'] * 100, 2)}%"
                    })

                if sku.get('campaign_tag') == config.get('campaign'):
                    b = round(season_bonus * 1.5)
                    conv += b
                    trace.append({
                        'rule': 'campaign_at_hero',
                        'sku': sku['sku_id'],
                        'delta': f'+{b}',
                        'dim': 'conv',
                        'data': f"campaign={sku['campaign_tag']}, bonus={season_bonus}"
                    })

                if float(sku['margin_pct']) > p['high_margin_threshold']:
                    mb = round(
                        (float(sku['margin_pct']) - p['avg_margin_pct'])
                        / p['avg_margin_pct'] * 20
                    )
                    margin += mb
                    trace.append({
                        'rule': 'high_margin_at_hero',
                        'sku': sku['sku_id'],
                        'delta': f'+{mb}',
                        'dim': 'margin',
                        'data': f"margin {sku['margin_pct']}% > threshold {p['high_margin_threshold']}%"
                    })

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

                if float(sku['margin_pct']) < p['low_margin_threshold']:
                    mp = -round(
                        (p['avg_margin_pct'] - float(sku['margin_pct']))
                        / p['avg_margin_pct'] * 25
                    )
                    margin += mp
                    trace.append({
                        'rule': 'low_margin_at_hero',
                        'sku': sku['sku_id'],
                        'delta': str(mp),
                        'dim': 'margin',
                        'data': f"margin {sku['margin_pct']}% < threshold {p['low_margin_threshold']}%"
                    })

                if sku['price_tier'] == 'budget':
                    bp = -round(p['hero_conv_bonus'] * 0.3)
                    conv += bp
                    trace.append({
                        'rule': 'budget_tier_at_hero',
                        'sku': sku['sku_id'],
                        'delta': str(bp),
                        'dim': 'conv',
                        'data': 'budget tier weakens brand signal at hero zone'
                    })

            if season_boost >= 1.5 and is_hero:
                sb = round(season_boost * 8)
                conv += sb
                trace.append({
                    'rule': 'high_season_at_hero',
                    'sku': sku['sku_id'],
                    'delta': f'+{sb}',
                    'dim': 'conv',
                    'data': f"boost {season_boost}x >= 1.5 in {config['season']}"
                })
            elif season_boost <= 0.7 and is_hero:
                sb = -round((1 - season_boost) * 15)
                conv += sb
                trace.append({
                    'rule': 'low_season_at_hero',
                    'sku': sku['sku_id'],
                    'delta': str(sb),
                    'dim': 'conv',
                    'data': f"boost {season_boost}x <= 0.7 in {config['season']}"
                })

        if len(zone_skus) > max_skus:
            overflow = len(zone_skus) - max_skus
            ep = -(overflow * round(int(zone['sq_ft']) / 100))
            exp += ep
            trace.append({
                'rule': 'zone_overcrowded',
                'zone': zone_id,
                'delta': str(ep),
                'dim': 'exp',
                'data': f"{len(zone_skus)} SKUs, max={max_skus} for {zone['sq_ft']}sqft"
            })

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
        bonus = round(real_freq * 50)
        penalty = -round(bonus * 0.5)
        if len(zones_with) == 1:
            exp += bonus
            trace.append({
                'rule': 'adjacency_satisfied',
                'pair': pair_key,
                'delta': f'+{bonus}',
                'dim': 'exp',
                'data': f"co_purchase={round(real_freq * 100, 1)}%"
            })
        elif len(zones_with) > 1:
            exp += penalty
            trace.append({
                'rule': 'adjacency_violated',
                'pair': pair_key,
                'delta': str(penalty),
                'dim': 'exp',
                'data': f"co_purchase={round(real_freq * 100, 1)}% — should be same zone"
            })

    clamp = lambda v: min(100, max(0, round(v)))
    conv = clamp(conv)
    margin = clamp(margin)
    exp = clamp(exp)
    brand = clamp(brand)

    WEIGHTS = {
        'maximise_conversion': {'conv': 0.6, 'margin': 0.2, 'exp': 0.15, 'brand': 0.05},
        'maximise_margin': {'conv': 0.2, 'margin': 0.5, 'exp': 0.2, 'brand': 0.1},
        'balanced': {'conv': 0.4, 'margin': 0.3, 'exp': 0.2, 'brand': 0.1}
    }
    w = WEIGHTS.get(config['business_objective'], WEIGHTS['balanced'])
    overall = clamp(conv * w['conv'] + margin * w['margin'] + exp * w['exp'] + brand * w['brand'])

    return {
        'overall': overall,
        'conversion': conv,
        'margin': margin,
        'experience': exp,
        'brand_visibility': brand,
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
            'zone_ranking_method': 'zone_type only (hero=1, aisle=2, back=3)',
            'traffic_score': 'not used',
            'note': 'All thresholds derived from real POS data. Recalculated on every request.'
        }
    }
