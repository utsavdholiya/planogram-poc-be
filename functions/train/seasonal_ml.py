import pandas as pd
from prophet import Prophet
from datetime import datetime
import logging

logging.getLogger('prophet').setLevel(logging.WARNING)
logging.getLogger('cmdstanpy').setLevel(logging.WARNING)

SEASON_MONTHS = {
    'summer': [3, 4, 5, 6],
    'monsoon': [7, 8, 9, 10],
    'winter': [11, 12, 1, 2],
}


def _month_to_season(month):
    for season, months in SEASON_MONTHS.items():
        if month in months:
            return season
    return 'monsoon'


def train(orders):
    """
    Prophet time-series forecasting for seasonal demand.
    Input: list of order dicts with 'cat_id', 'order_date', 'units_sold'.
    Returns: {cat_id: {summer: 1.4, monsoon: 0.8, ...}}.
    """
    if not orders:
        return {}

    df = pd.DataFrame(orders)
    df['order_date'] = pd.to_datetime(df['order_date'])
    df['units_sold'] = df['units_sold'].astype(int)

    # Group by category and date -> daily units sold
    daily = df.groupby(['cat_id', 'order_date'])['units_sold'].sum().reset_index()
    daily.columns = ['cat_id', 'ds', 'y']

    categories = daily['cat_id'].unique()
    result = {}

    for cat in categories:
        cat_data = daily[daily['cat_id'] == cat][['ds', 'y']].copy()

        if len(cat_data) < 10:
            # Not enough data for Prophet — use simple ratio
            cat_data['month'] = cat_data['ds'].dt.month
            cat_data['season'] = cat_data['month'].apply(_month_to_season)
            overall_avg = cat_data['y'].mean()
            if overall_avg <= 0:
                result[cat] = {s: 1.0 for s in SEASON_MONTHS}
                continue
            boosts = {}
            for season in SEASON_MONTHS:
                season_data = cat_data[cat_data['season'] == season]['y']
                season_avg = season_data.mean() if len(season_data) > 0 else overall_avg
                boosts[season] = round(season_avg / overall_avg, 2)
            result[cat] = boosts
            continue

        # Fit Prophet
        model = Prophet(
            yearly_seasonality=True,
            weekly_seasonality=False,
            daily_seasonality=False,
        )
        model.fit(cat_data)

        # Predict next 12 months at monthly granularity
        future = model.make_future_dataframe(periods=365, freq='D')
        forecast = model.predict(future)

        # Take last 12 months of predictions
        forecast_recent = forecast.tail(365).copy()
        forecast_recent['month'] = forecast_recent['ds'].dt.month
        forecast_recent['season'] = forecast_recent['month'].apply(_month_to_season)

        overall_avg = max(forecast_recent['yhat'].mean(), 0.01)

        boosts = {}
        for season in SEASON_MONTHS:
            season_data = forecast_recent[forecast_recent['season'] == season]['yhat']
            season_avg = season_data.mean() if len(season_data) > 0 else overall_avg
            boosts[season] = round(max(season_avg, 0) / overall_avg, 2)

        result[cat] = boosts

    return result
