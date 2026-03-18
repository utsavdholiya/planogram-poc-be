import pandas as pd
import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.preprocessing import LabelEncoder

SEASON_MAP = {
    1: 'winter', 2: 'winter', 3: 'neutral',
    4: 'summer', 5: 'summer', 6: 'summer',
    7: 'summer', 8: 'monsoon', 9: 'monsoon',
    10: 'festive', 11: 'winter', 12: 'winter'
}

SEASON_ENCODE = {'winter': 0, 'neutral': 1, 'summer': 2, 'monsoon': 3, 'festive': 4}


def train(orders, footfall_rows):
    """
    GradientBoosting conversion rate prediction.
    Input: orders + footfall from DB.
    Returns: {cat_id: predicted_conversion_rate}.
    """
    if not orders or not footfall_rows:
        return {}

    avg_footfall = np.mean([int(f['weekly_count']) for f in footfall_rows])
    if avg_footfall <= 0:
        return {}

    df = pd.DataFrame(orders)
    df['order_date'] = pd.to_datetime(df['order_date'])
    df['units_sold'] = df['units_sold'].astype(int)
    df['week'] = df['order_date'].dt.isocalendar().week.astype(int)
    df['year'] = df['order_date'].dt.year
    df['month'] = df['order_date'].dt.month
    df['season'] = df['month'].map(SEASON_MAP)
    df['season_encoded'] = df['season'].map(SEASON_ENCODE)

    # Weekly aggregation per category
    weekly = df.groupby(['cat_id', 'year', 'week']).agg(
        weekly_units_sold=('units_sold', 'sum'),
        month=('month', 'first'),
        season_encoded=('season_encoded', 'first'),
    ).reset_index()

    weekly['avg_weekly_footfall'] = avg_footfall
    weekly['conversion_rate'] = weekly['weekly_units_sold'] / weekly['avg_weekly_footfall']

    cat_encoder = LabelEncoder()
    weekly['category_encoded'] = cat_encoder.fit_transform(weekly['cat_id'])

    features = ['weekly_units_sold', 'avg_weekly_footfall', 'month', 'season_encoded', 'category_encoded']
    X = weekly[features].values
    y = weekly['conversion_rate'].values

    if len(X) < 5:
        return {}

    model = GradientBoostingRegressor(
        n_estimators=100,
        max_depth=4,
        learning_rate=0.1,
        random_state=42,
    )
    model.fit(X, y)

    result = {}
    for cat in weekly['cat_id'].unique():
        cat_data = weekly[weekly['cat_id'] == cat]
        latest = cat_data.sort_values(['year', 'week']).iloc[-1]
        pred_features = np.array([[
            latest['weekly_units_sold'],
            latest['avg_weekly_footfall'],
            latest['month'],
            latest['season_encoded'],
            latest['category_encoded'],
        ]])
        pred = model.predict(pred_features)[0]
        result[cat] = round(max(float(pred), 0.0001), 6)

    return result
