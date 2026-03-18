from db import get_ml_params
from decimal import Decimal
import statistics


def _dejson(obj):
    """Recursively convert Decimal to int/float for JSON safety."""
    if isinstance(obj, Decimal):
        return int(obj) if obj == int(obj) else float(obj)
    if isinstance(obj, dict):
        return {k: _dejson(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_dejson(i) for i in obj]
    return obj


def calculate_all_params(store_id: str, skus: list) -> dict:
    # ── Load ML params (no fallback — training required) ──────────────────
    adjacency_raw = get_ml_params(store_id, 'adjacency')
    seasonal_raw = get_ml_params(store_id, 'seasonal')
    conversion_raw = get_ml_params(store_id, 'conversion')

    if not adjacency_raw or not seasonal_raw or not conversion_raw:
        missing = []
        if not adjacency_raw:
            missing.append('adjacency')
        if not seasonal_raw:
            missing.append('seasonal')
        if not conversion_raw:
            missing.append('conversion')
        raise ValueError(
            f"ML models not trained for store {store_id}. "
            f"Missing: {', '.join(missing)}. Train models first via POST /ml/train."
        )

    adjacency_data = _dejson(adjacency_raw.get('data', {}))
    seasonal_data = _dejson(seasonal_raw.get('data', {}))
    conversion_data = _dejson(conversion_raw.get('data', {}))

    ml_trained_at = adjacency_raw.get('trained_at', '')

    # ── Build co_purchase_frequency from ML adjacency (includes lift) ─────
    co_purchase_frequency = {}
    for pair_key, pair_data in adjacency_data.items():
        co_purchase_frequency[pair_key] = {
            'category_a': pair_data['category_a'],
            'category_b': pair_data['category_b'],
            'frequency': float(pair_data.get('frequency', 0)),
            'frequency_pct': float(pair_data.get('frequency_pct', 0)),
            'lift': float(pair_data.get('lift', 1.0)),
            'confidence': float(pair_data.get('confidence', 0)),
            'support': float(pair_data.get('support', 0)),
            'bills_together': int(pair_data.get('bills_together', 0)),
            'total_bills': int(pair_data.get('total_bills', 0)),
            'should_be_adjacent': float(pair_data.get('lift', 1.0)) > 1.2,
        }

    # ── Build seasonal_boosts from ML Prophet output ──────────────────────
    seasonal_boosts = {}
    for cat_id, boosts in seasonal_data.items():
        seasonal_boosts[cat_id] = {
            s: float(boosts.get(s, 1.0))
            for s in ('summer', 'monsoon', 'winter')
        }

    # ── Build conversion_rates from ML XGBoost output ─────────────────────
    conversion_rates = {
        cat: float(rate) for cat, rate in conversion_data.items()
    }

    # ── Build adjacency_rules from pairs where lift > 1.2 ────────────────
    adjacency_rules = []
    for i, (pair, data) in enumerate(sorted(
        [(p, d) for p, d in co_purchase_frequency.items() if d['should_be_adjacent']],
        key=lambda x: x[1]['lift'], reverse=True
    )):
        lift = data['lift']
        adjacency_rules.append({
            'rule_id': f"adj_{str(i + 1).zfill(2)}",
            'name': f"{data['category_a']} + {data['category_b']}",
            'categories': [data['category_a'], data['category_b']],
            'co_purchase_pct': data['frequency_pct'],
            'lift': lift,
            'score_bonus': max(2, round(lift * 3)),
            'penalty': -max(1, round(lift * 1.5)),
            'enabled': True
        })

    # ── Scoring params (from SKU metadata, not ML) ───────────────────────
    all_conv = list(conversion_rates.values())
    avg_conv = round(statistics.mean(all_conv), 6) if all_conv else 0.001
    all_margins = [float(s['margin_pct']) for s in skus]
    avg_margin = round(statistics.mean(all_margins), 2)
    avg_footprint = round(statistics.mean([int(s['floor_space']) for s in skus]), 2)
    top_conv = max(all_conv + [avg_conv])
    hero_bonus = round((top_conv / avg_conv - 1) * 20) if avg_conv > 0 else 10
    base_conv = 70

    total_bills = max(
        (d.get('total_bills', 0) for d in co_purchase_frequency.values()),
        default=0
    )

    adj_bonuses, adj_penalties = {}, {}
    for pair, data in co_purchase_frequency.items():
        if data['should_be_adjacent']:
            lift = data['lift']
            adj_bonuses[pair] = max(2, round(lift * 3))
            adj_penalties[pair] = -max(1, round(lift * 1.5))

    seasons = ['summer', 'monsoon', 'winter']
    seasonal_bonuses = {}
    for cat, boosts in seasonal_boosts.items():
        seasonal_bonuses[cat] = {
            s: round((boosts.get(s, 1.0) - 1) * base_conv * 0.3)
            for s in seasons
        }

    return {
        'conversion_rates': conversion_rates,
        'co_purchase_frequency': co_purchase_frequency,
        'seasonal_boosts': seasonal_boosts,
        'adjacency_rules': adjacency_rules,
        'scoring_params': {
            'base_conv_score': base_conv,
            'base_margin_score': 70,
            'base_exp_score': 70,
            'base_brand_score': 70,
            'avg_conversion_rate': avg_conv,
            'avg_margin_pct': avg_margin,
            'high_margin_threshold': round(avg_margin * 1.2, 2),
            'low_margin_threshold': round(avg_margin * 0.65, 2),
            'avg_sku_footprint': avg_footprint,
            'hero_conv_bonus': hero_bonus,
            'adjacency_bonuses': adj_bonuses,
            'adjacency_penalties': adj_penalties,
            'seasonal_conv_bonuses': seasonal_bonuses,
            'total_bills_analysed': total_bills,
            'date_range': {
                'from': ml_trained_at[:10] if ml_trained_at else '',
                'to': ml_trained_at[:10] if ml_trained_at else ''
            },
            'ml_trained': True,
            'ml_trained_at': ml_trained_at,
        },
        'ml_metadata': {
            'adjacency_model': 'fp_growth',
            'seasonal_model': 'prophet',
            'conversion_model': 'gradient_boosting',
            'trained_at': ml_trained_at,
        }
    }
