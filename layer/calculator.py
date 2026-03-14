from db import get_orders_for_store, get_footfall
from itertools import combinations
from datetime import datetime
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

SEASON_MAP = {
    '01': 'winter', '02': 'winter', '03': 'neutral',
    '04': 'summer', '05': 'summer', '06': 'summer',
    '07': 'summer', '08': 'monsoon', '09': 'monsoon',
    '10': 'festive', '11': 'winter', '12': 'winter'
}


def calculate_all_params(store_id: str, skus: list) -> dict:
    raw_orders = _dejson(get_orders_for_store(store_id))
    footfall_rows = _dejson(get_footfall(store_id))

    if not raw_orders:
        raise ValueError(
            f"No orders found for store {store_id}. "
            "Please upload orders data before generating a planogram."
        )
    if not footfall_rows:
        raise ValueError(
            f"No footfall data found for store {store_id}. "
            "Please enter weekly footfall data before generating a planogram."
        )

    avg_weekly_footfall = statistics.mean(
        [int(f['weekly_count']) for f in footfall_rows]
    )

    orders = []
    for o in raw_orders:
        date = str(o['order_date'])
        month = date[5:7]
        orders.append({
            'bill_no': o['bill_no'],
            'order_date': date,
            'cat_id': o['cat_id'],
            'sku_id': o['sku_id'],
            'units_sold': int(o['units_sold']),
            'month': month,
            'season': SEASON_MAP.get(month, 'neutral')
        })

    dates = [datetime.fromisoformat(o['order_date']) for o in orders]
    min_date = min(dates)
    max_date = max(dates)
    total_weeks = max(1.0, (max_date - min_date).days / 7.0)

    cat_totals = {}
    for o in orders:
        cat_totals[o['cat_id']] = cat_totals.get(o['cat_id'], 0) + o['units_sold']
    weekly_units_sold = {
        cat: round(total / total_weeks, 2)
        for cat, total in cat_totals.items()
    }

    conversion_rates = {
        cat: round(weekly / avg_weekly_footfall, 6)
        for cat, weekly in weekly_units_sold.items()
    }

    bills = {}
    for o in orders:
        bills.setdefault(o['bill_no'], set()).add(o['cat_id'])

    total_bills = len(bills)
    pair_counts = {}
    for cats in bills.values():
        for a, b in combinations(sorted(cats), 2):
            key = f"{a}|{b}"
            pair_counts[key] = pair_counts.get(key, 0) + 1

    co_purchase_frequency = {}
    for pair, count in pair_counts.items():
        cat_a, cat_b = pair.split('|')
        freq = round(count / total_bills, 4) if total_bills > 0 else 0
        co_purchase_frequency[pair] = {
            'category_a': cat_a,
            'category_b': cat_b,
            'frequency': freq,
            'frequency_pct': round(freq * 100, 1),
            'bills_together': count,
            'total_bills': total_bills,
            'should_be_adjacent': freq >= 0.20
        }

    adjacency_rules = []
    for i, (pair, data) in enumerate(sorted(
        [(p, d) for p, d in co_purchase_frequency.items() if d['should_be_adjacent']],
        key=lambda x: x[1]['frequency'], reverse=True
    )):
        adjacency_rules.append({
            'rule_id': f"adj_{str(i + 1).zfill(2)}",
            'name': f"{data['category_a']} + {data['category_b']}",
            'categories': [data['category_a'], data['category_b']],
            'co_purchase_pct': data['frequency_pct'],
            'score_bonus': round(data['frequency'] * 50),
            'penalty': -round(data['frequency'] * 25),
            'enabled': True
        })

    seasons = ['summer', 'monsoon', 'festive', 'winter', 'neutral']
    months_in_season = {'summer': 4, 'monsoon': 2, 'festive': 1, 'winter': 4, 'neutral': 1}

    cat_season_units = {}
    for o in orders:
        cat_season_units.setdefault(o['cat_id'], {})
        cat_season_units[o['cat_id']][o['season']] = (
            cat_season_units[o['cat_id']].get(o['season'], 0) + o['units_sold']
        )

    seasonal_boosts = {}
    for cat, season_data in cat_season_units.items():
        total = sum(season_data.values())
        monthly_avg = total / 12 if total > 0 else 1
        seasonal_boosts[cat] = {
            s: round((season_data.get(s, 0) / months_in_season[s]) / monthly_avg, 2)
            if monthly_avg > 0 else 1.0
            for s in seasons
        }

    all_conv = list(conversion_rates.values())
    avg_conv = round(statistics.mean(all_conv), 6) if all_conv else 0.001
    all_margins = [float(s['margin_pct']) for s in skus]
    avg_margin = round(statistics.mean(all_margins), 2)
    avg_footprint = round(statistics.mean([int(s['floor_space']) for s in skus]), 2)
    top_conv = max(all_conv + [avg_conv])
    hero_bonus = round((top_conv / avg_conv - 1) * 20) if avg_conv > 0 else 10
    base_conv = min(100, max(0, round(avg_conv * 100 * 15)))

    adj_bonuses, adj_penalties = {}, {}
    for pair, data in co_purchase_frequency.items():
        if data['should_be_adjacent']:
            adj_bonuses[pair] = round(data['frequency'] * 50)
            adj_penalties[pair] = -round(data['frequency'] * 25)

    seasonal_bonuses = {}
    for cat, boosts in seasonal_boosts.items():
        seasonal_bonuses[cat] = {
            s: round((boosts[s] - 1) * base_conv * 0.3)
            for s in seasons
        }

    return {
        'avg_weekly_footfall': avg_weekly_footfall,
        'weekly_units_sold': weekly_units_sold,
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
                'from': min_date.date().isoformat(),
                'to': max_date.date().isoformat()
            }
        }
    }
