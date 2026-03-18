import pandas as pd
from mlxtend.frequent_patterns import fpgrowth, association_rules
from mlxtend.preprocessing import TransactionEncoder


def train(orders):
    """
    FP-Growth association mining on order baskets.
    Input: list of order dicts with 'bill_no' and 'cat_id'.
    Returns: dict of {cat_a|cat_b: {frequency, lift, confidence, support, should_be_adjacent}}.
    """
    # Build transaction baskets: {bill_no: [cat_id, ...]}
    baskets = {}
    for o in orders:
        baskets.setdefault(o['bill_no'], set()).add(o['cat_id'])

    transactions = [list(cats) for cats in baskets.values()]

    if len(transactions) < 5:
        return {}

    # One-hot encode
    te = TransactionEncoder()
    te_array = te.fit(transactions).transform(transactions)
    df = pd.DataFrame(te_array, columns=te.columns_)

    # Run FP-Growth
    freq_items = fpgrowth(df, min_support=0.05, use_colnames=True)

    if freq_items.empty:
        return {}

    # Generate association rules
    rules = association_rules(freq_items, metric='lift', min_threshold=1.0)

    if rules.empty:
        return {}

    total_bills = len(baskets)
    result = {}

    for _, row in rules.iterrows():
        antecedents = sorted(list(row['antecedents']))
        consequents = sorted(list(row['consequents']))

        # Only keep pairwise rules (single antecedent -> single consequent)
        if len(antecedents) != 1 or len(consequents) != 1:
            continue

        cat_a, cat_b = sorted([antecedents[0], consequents[0]])
        pair_key = f"{cat_a}|{cat_b}"

        # Keep the higher-lift direction if duplicate
        if pair_key in result and result[pair_key]['lift'] >= float(row['lift']):
            continue

        support = float(row['support'])
        bills_together = round(support * total_bills)

        result[pair_key] = {
            'category_a': cat_a,
            'category_b': cat_b,
            'frequency': round(support, 4),
            'frequency_pct': round(support * 100, 1),
            'lift': round(float(row['lift']), 3),
            'confidence': round(float(row['confidence']), 4),
            'support': round(support, 4),
            'bills_together': bills_together,
            'total_bills': total_bills,
            'should_be_adjacent': float(row['lift']) > 1.2,
        }

    return result
