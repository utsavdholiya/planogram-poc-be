import json
import logging
import os
import time
import traceback
from datetime import datetime
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key

from adjacency_ml import train as train_adjacency
from seasonal_ml import train as train_seasonal
from conversion_ml import train as train_conversion

logger = logging.getLogger()
logger.setLevel(logging.INFO)

_tables = {}


def _get_table(env_var):
    if env_var not in _tables:
        table_name = os.environ.get(env_var)
        if not table_name:
            raise ValueError(f"Environment variable {env_var} not set")
        _tables[env_var] = boto3.resource('dynamodb').Table(table_name)
    return _tables[env_var]


def _dejson(obj):
    if isinstance(obj, Decimal):
        return int(obj) if obj == int(obj) else float(obj)
    if isinstance(obj, dict):
        return {k: _dejson(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_dejson(i) for i in obj]
    return obj


def _to_dynamo(obj):
    """Convert floats to Decimal for DynamoDB."""
    if isinstance(obj, float):
        return Decimal(str(round(obj, 6)))
    if isinstance(obj, dict):
        return {k: _to_dynamo(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_dynamo(i) for i in obj]
    return obj


def _get_orders(store_id):
    logger.info(f"[ORDERS] Fetching orders for store {store_id}...")
    items, kwargs = [], {
        'KeyConditionExpression': Key('store_id').eq(store_id)
    }
    table = _get_table('ORDERS_TABLE')
    pages = 0
    while True:
        r = table.query(**kwargs)
        items.extend(r['Items'])
        pages += 1
        if 'LastEvaluatedKey' not in r:
            break
        kwargs['ExclusiveStartKey'] = r['LastEvaluatedKey']
    logger.info(f"[ORDERS] Fetched {len(items)} orders in {pages} page(s)")
    return _dejson(items)


def _get_footfall(store_id):
    logger.info(f"[FOOTFALL] Fetching footfall for store {store_id}...")
    r = _get_table('FOOTFALL_TABLE').query(
        KeyConditionExpression=Key('store_id').eq(store_id)
    )
    items = _dejson(r['Items'])
    logger.info(f"[FOOTFALL] Fetched {len(items)} footfall records")
    return items


def _respond(status_code, body):
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
        },
        'body': json.dumps(body),
    }


def _handle_train(body):
    total_start = time.time()
    store_id = body.get('store_id')
    if not store_id:
        return _respond(400, {'error': 'store_id is required'})

    logger.info(f"[TRAIN] ========== Starting ML training for store {store_id} ==========")

    orders = _get_orders(store_id)
    if not orders:
        logger.warning(f"[TRAIN] No orders found for store {store_id}")
        return _respond(422, {'error': f'No orders found for store {store_id}. Upload orders first.'})

    footfall = _get_footfall(store_id)
    if not footfall:
        logger.warning(f"[TRAIN] No footfall data for store {store_id}")
        return _respond(422, {'error': f'No footfall data for store {store_id}. Add footfall first.'})

    ml_table = _get_table('ML_PARAMS_TABLE')
    trained_at = datetime.utcnow().isoformat()

    # ── Train adjacency (FP-Growth) ──────────────────────────────────────
    logger.info(f"[ADJACENCY] Training FP-Growth on {len(orders)} orders...")
    t0 = time.time()
    adjacency_result = train_adjacency(orders)
    elapsed = time.time() - t0
    logger.info(f"[ADJACENCY] Done — {len(adjacency_result)} pairs found in {elapsed:.1f}s")

    t0 = time.time()
    ml_table.put_item(Item=_to_dynamo({
        'store_id': store_id,
        'param_type': 'adjacency',
        'data': adjacency_result,
        'trained_at': trained_at,
        'model': 'fp_growth',
        'pairs_count': len(adjacency_result),
    }))
    logger.info(f"[ADJACENCY] Saved to DynamoDB in {time.time() - t0:.1f}s")

    # ── Train seasonal (Prophet) ─────────────────────────────────────────
    logger.info(f"[SEASONAL] Training Prophet on {len(orders)} orders...")
    t0 = time.time()
    seasonal_result = train_seasonal(orders)
    elapsed = time.time() - t0
    logger.info(f"[SEASONAL] Done — {len(seasonal_result)} categories in {elapsed:.1f}s")

    t0 = time.time()
    ml_table.put_item(Item=_to_dynamo({
        'store_id': store_id,
        'param_type': 'seasonal',
        'data': seasonal_result,
        'trained_at': trained_at,
        'model': 'prophet',
        'categories_count': len(seasonal_result),
    }))
    logger.info(f"[SEASONAL] Saved to DynamoDB in {time.time() - t0:.1f}s")

    # ── Train conversion (GradientBoosting) ──────────────────────────────
    logger.info(f"[CONVERSION] Training GradientBoosting on {len(orders)} orders + {len(footfall)} footfall records...")
    t0 = time.time()
    conversion_result = train_conversion(orders, footfall)
    elapsed = time.time() - t0
    logger.info(f"[CONVERSION] Done — {len(conversion_result)} categories in {elapsed:.1f}s")

    t0 = time.time()
    ml_table.put_item(Item=_to_dynamo({
        'store_id': store_id,
        'param_type': 'conversion',
        'data': conversion_result,
        'trained_at': trained_at,
        'model': 'gradient_boosting',
        'categories_count': len(conversion_result),
    }))
    logger.info(f"[CONVERSION] Saved to DynamoDB in {time.time() - t0:.1f}s")

    total_elapsed = time.time() - total_start
    logger.info(
        f"[TRAIN] ========== Training complete for {store_id} in {total_elapsed:.1f}s ==========\n"
        f"  Adjacency pairs: {len(adjacency_result)}\n"
        f"  Seasonal categories: {len(seasonal_result)}\n"
        f"  Conversion categories: {len(conversion_result)}"
    )

    return _respond(200, {
        'status': 'trained',
        'store_id': store_id,
        'trained_at': trained_at,
        'elapsed_seconds': round(total_elapsed, 1),
        'adjacency_pairs': len(adjacency_result),
        'seasonal_categories': len(seasonal_result),
        'conversion_categories': len(conversion_result),
    })


def _handle_status(params):
    store_id = params.get('store_id')
    if not store_id:
        return _respond(400, {'error': 'store_id is required'})

    logger.info(f"[STATUS] Checking ML status for store {store_id}")
    ml_table = _get_table('ML_PARAMS_TABLE')
    result = {}

    for param_type in ('adjacency', 'seasonal', 'conversion'):
        r = ml_table.get_item(Key={'store_id': store_id, 'param_type': param_type})
        item = r.get('Item')
        if item:
            result[param_type] = {
                'trained': True,
                'trained_at': item.get('trained_at', ''),
                'model': item.get('model', ''),
            }
            if param_type == 'adjacency':
                result[param_type]['pairs_count'] = int(item.get('pairs_count', 0))
            else:
                result[param_type]['categories_count'] = int(item.get('categories_count', 0))
        else:
            result[param_type] = {'trained': False}

    logger.info(f"[STATUS] {store_id}: adj={result['adjacency'].get('trained')}, "
                f"sea={result['seasonal'].get('trained')}, conv={result['conversion'].get('trained')}")
    return _respond(200, result)


def handler(event, context):
    try:
        method = event.get('requestContext', {}).get('http', {}).get('method', 'GET')
        path = event.get('rawPath', event.get('path', ''))
        logger.info(f"[HANDLER] {method} {path}")

        if method == 'POST' and '/ml/train' in path:
            body = json.loads(event.get('body', '{}') or '{}')
            return _handle_train(body)
        elif method == 'GET' and '/ml/status' in path:
            params = event.get('queryStringParameters') or {}
            return _handle_status(params)
        else:
            logger.warning(f"[HANDLER] No route matched: {method} {path}")
            return _respond(404, {'error': 'Not found'})
    except Exception as e:
        logger.error(f"[HANDLER] Unhandled exception: {e}\n{traceback.format_exc()}")
        return _respond(500, {'error': str(e)})
