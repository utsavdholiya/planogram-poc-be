import statistics


def generate_explanations(layout, placement_reasons, scores,
                          derived_params, config, zones, skus):
    p = derived_params['scoring_params']
    co_purch = derived_params['co_purchase_frequency']
    seasonal = derived_params['seasonal_boosts']
    conv_rates = derived_params['conversion_rates']
    season = config['season']
    objective = config['business_objective']
    sku_map = {s['sku_id']: s for s in skus}
    zone_map = {z['zone_id']: z for z in zones}

    zone_explanations = []
    for zone_id, sku_ids in layout.items():
        zone = zone_map.get(zone_id, {})
        zone_skus = [sku_map[sid] for sid in sku_ids if sid in sku_map]
        if not zone_skus:
            continue

        is_hero = zone.get('zone_type') == 'hero'
        zone_convs = [
            conv_rates.get(s['cat_id'], p['avg_conversion_rate'])
            for s in zone_skus
        ]
        zone_avg_conv = statistics.mean(zone_convs)
        zone_avg_margin = statistics.mean([float(s['margin_pct']) for s in zone_skus])
        zone_avg_boost = statistics.mean([
            seasonal.get(s['cat_id'], {}).get(season, 1.0) for s in zone_skus
        ])
        zone_cat_ids = {s['cat_id'] for s in zone_skus}

        confirmed_pairs = [
            f"{d['category_a']} + {d['category_b']} ({d['frequency_pct']}% co-purchase)"
            for pair, d in co_purch.items()
            if d['category_a'] in zone_cat_ids and d['category_b'] in zone_cat_ids
            and d['should_be_adjacent']
        ]

        if is_hero:
            headline = (
                f"Hero zone — highest visibility. "
                f"Best conversion categories assigned here "
                f"({round(zone_avg_conv * 100, 2)}% avg conv)."
            )
        elif zone.get('zone_type') == 'back':
            headline = (
                f"Back zone — lowest visibility. "
                f"Low-priority and off-season categories "
                f"({round(zone_avg_boost, 2)}x season boost)."
            )
        else:
            headline = (
                f"{zone.get('zone_name')} — mid-range visibility. "
                f"Categories grouped by co-purchase affinity and space fit."
            )

        lines = [
            f"Zone avg conversion: {round(zone_avg_conv * 100, 2)}% vs store avg "
            f"{round(p['avg_conversion_rate'] * 100, 2)}% "
            f"({round(zone_avg_conv / p['avg_conversion_rate'], 1)}x).",

            f"Avg margin: {round(zone_avg_margin, 1)}% "
            f"(store avg {p['avg_margin_pct']}%).",

            f"Season demand ({season}): {round(zone_avg_boost, 2)}x average from "
            f"{p['total_bills_analysed']} bills "
            f"({p['date_range']['from']} to {p['date_range']['to']})."
        ]
        if confirmed_pairs:
            lines.append(f"Co-purchase grouping: {'; '.join(confirmed_pairs)}.")
        if is_hero and zone_avg_boost >= 1.3:
            lines.append(
                f"High seasonal demand ({round(zone_avg_boost, 2)}x >= 1.3) "
                f"confirms hero placement for {season}."
            )

        lead = zone_skus[0]['sku_name'] if zone_skus else 'lead SKU'
        if is_hero:
            action = (
                f"Place '{lead}' at eye level at zone entrance "
                f"with clear pricing and demo unit."
            )
            if config.get('campaign'):
                action += f" Activate '{config['campaign']}' campaign materials."
        elif zone.get('zone_type') == 'back':
            action = (
                "Add directional signage from entry. "
                "Consider bundle pricing with higher-traffic zone products."
            )
        else:
            action = (
                f"Maintain clear aisle access. All {len(zone_skus)} SKUs "
                f"must have visible price cards."
            )
            if confirmed_pairs:
                action += " Keep co-purchase pairs on adjacent shelves within the zone."

        zone_explanations.append({
            'zone_id': zone_id,
            'zone_name': zone.get('zone_name'),
            'headline': headline,
            'explanation': ' '.join(lines),
            'data_cited': (
                f"conv={round(zone_avg_conv * 100, 2)}%, "
                f"boost={round(zone_avg_boost, 2)}x, "
                f"bills={p['total_bills_analysed']}, "
                f"period={p['date_range']['from']}->{p['date_range']['to']}"
            ),
            'action_for_manager': action
        })

    # Top 3 and bottom 3 SKUs
    sku_scores = []
    for sku in skus:
        conv = conv_rates.get(sku['cat_id'], p['avg_conversion_rate'])
        boost = seasonal.get(sku['cat_id'], {}).get(season, 1.0)
        margin_val = float(sku['margin_pct'])
        if objective == 'balanced':
            score = (conv * 6000 + margin_val * 0.4 * 100) * boost
        elif objective == 'maximise_conversion':
            score = conv * boost * 10000
        else:
            score = margin_val * boost * 100
        sku_scores.append((sku, score, conv, boost, margin_val))

    top_3 = sorted(sku_scores, key=lambda x: x[1], reverse=True)[:3]
    top_3_result = [{
        'sku_id': s['sku_id'],
        'sku_name': s['sku_name'],
        'why': (
            f"Conv {round(c * 100, 2)}% "
            f"({round(c / p['avg_conversion_rate'], 1)}x avg), "
            f"margin {m}%, {season} boost {b}x."
        ),
        'action': (
            f"Ensure hero display placement. Add promotional signage."
            + (f" Activate '{s['campaign_tag']}' campaign."
               if s.get('campaign_tag') else "")
        )
    } for s, _, c, b, m in top_3]

    bottom_3 = sorted(sku_scores, key=lambda x: x[1])[:3]
    bottom_3_result = []
    for s, _, c, b, m in bottom_3:
        issues = []
        if c < p['avg_conversion_rate']:
            issues.append(
                f"conv {round(c * 100, 2)}% < avg {round(p['avg_conversion_rate'] * 100, 2)}%"
            )
        if b < 0.8:
            issues.append(f"{season} boost only {b}x")
        if m < p['low_margin_threshold']:
            issues.append(f"margin {m}% < threshold {p['low_margin_threshold']}%")
        if c < p['avg_conversion_rate'] * 0.4:
            action = "Remove from floor — conversion too low."
        elif b < 0.7:
            action = f"Move to back zone for {season} — revisit at peak season."
        else:
            action = "Bundle with adjacent high-performing SKU. Add cross-sell signage."
        bottom_3_result.append({
            'sku_id': s['sku_id'],
            'sku_name': s['sku_name'],
            'issue': '; '.join(issues) or 'Below average combined score',
            'action': action
        })

    # Executive summary
    top_cat = max(conv_rates.items(), key=lambda x: x[1]) if conv_rates else ('N/A', 0)
    best_pairs = sorted(
        [d for d in co_purch.values() if d['should_be_adjacent']],
        key=lambda x: x['frequency'], reverse=True
    )
    pair_text = ''
    if best_pairs:
        bp = best_pairs[0]
        pair_text = (
            f" Strongest pair {bp['category_a']} + {bp['category_b']} "
            f"({bp['frequency_pct']}%, {bp['bills_together']}/{bp['total_bills']} bills) "
            f"grouped in same zone."
        )

    summary = (
        f"Layout scored {scores['overall']}/100 "
        f"(conv {scores['conversion']}, margin {scores['margin']}, "
        f"exp {scores['experience']}) from {p['total_bills_analysed']} bills "
        f"{p['date_range']['from']} to {p['date_range']['to']}. "
        f"Top category {top_cat[0]} at {round(top_cat[1] * 100, 2)}% conversion "
        f"({round(seasonal.get(top_cat[0], {}).get(season, 1.0), 2)}x {season} boost) "
        f"assigned to hero zone."
        f"{pair_text}"
    )

    return {
        'zone_explanations': zone_explanations,
        'top_3_skus_to_promote': top_3_result,
        'bottom_3_skus_to_review': bottom_3_result,
        'executive_summary': summary,
        'generated_by': 'explanation_engine_v1',
        'llm_used': False
    }
