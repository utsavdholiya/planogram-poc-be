import anthropic
import json

SYSTEM_PROMPT = """
You are a retail planogram expert writing explanations for store managers.
Placement decisions have already been made by a rule engine using real POS data.
Your only job is to explain WHY in clear plain English.
Every explanation MUST cite the specific numbers provided to you.
Do not invent numbers. Do not give generic retail advice.
Write for a store manager, not a data scientist.
Return ONLY valid JSON. No markdown. No text outside the JSON.
"""


def generate_explanations(layout, placement_reasons, scores,
                          derived_params, config, zones, skus, api_key):
    p = derived_params['scoring_params']
    co_purch = derived_params['co_purchase_frequency']
    seasonal = derived_params['seasonal_boosts']
    sku_map = {s['sku_id']: s for s in skus}
    zone_map = {z['zone_id']: z for z in zones}

    zone_summaries = []
    for zone_id, sku_ids in layout.items():
        zone = zone_map.get(zone_id, {})
        zone_skus = [sku_map[sid] for sid in sku_ids if sid in sku_map]
        zone_summaries.append({
            'zone_id': zone_id,
            'zone_name': zone.get('zone_name'),
            'zone_type': zone.get('zone_type'),
            'skus': [{
                'sku_id': s['sku_id'],
                'sku_name': s['sku_name'],
                'reason_data': placement_reasons.get(s['sku_id'], {})
            } for s in zone_skus]
        })

    adj_pairs = [
        f"{d['category_a']} + {d['category_b']}: {d['frequency_pct']}% "
        f"({d['bills_together']}/{d['total_bills']} bills)"
        for d in co_purch.values() if d['should_be_adjacent']
    ]

    prompt = f"""
Placement decisions made by rule engine. Explain each zone in plain English. Cite numbers.

CONTEXT:
Store: {config.get('store_name')} | Season: {config['season']}
Objective: {config['business_objective']} | Campaign: {config.get('campaign', 'none')}
Bills analysed: {p['total_bills_analysed']} | Period: {p['date_range']['from']} to {p['date_range']['to']}
Store avg conversion: {round(p['avg_conversion_rate'] * 100, 2)}% | Avg margin: {p['avg_margin_pct']}%
Layout score: {scores['overall']}/100

ZONE PLACEMENTS:
{json.dumps(zone_summaries, indent=2)}

CO-PURCHASE PAIRS:
{json.dumps(adj_pairs, indent=2)}

Return this exact JSON:
{{
  "zone_explanations": [{{
    "zone_id":"z1","zone_name":"Entry Zone",
    "headline":"one sentence why this zone is set up this way",
    "explanation":"2-3 sentences citing specific numbers",
    "data_cited":"list exact numbers used",
    "action_for_manager":"one concrete action"
  }}],
  "top_3_skus_to_promote": [{{"sku_id":"","sku_name":"","why":"cite data","action":""}}],
  "bottom_3_skus_to_review": [{{"sku_id":"","sku_name":"","issue":"cite data","action":"Move/Bundle/Remove with reason"}}],
  "executive_summary":"3 sentences citing score and key data points"
}}
"""
    client = anthropic.Anthropic(api_key=api_key)
    r = client.messages.create(
        model='claude-sonnet-4-20250514',
        max_tokens=3000,
        system=SYSTEM_PROMPT,
        messages=[{'role': 'user', 'content': prompt}]
    )
    return json.loads(
        r.content[0].text.replace('```json', '').replace('```', '').strip()
    )
