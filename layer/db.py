import boto3
import os
from boto3.dynamodb.conditions import Key, Attr

_tables = {}


def get_table(env_var):
    if env_var not in _tables:
        table_name = os.environ.get(env_var)
        if not table_name:
            raise ValueError(f"Environment variable {env_var} not set")
        _tables[env_var] = boto3.resource('dynamodb').Table(table_name)
    return _tables[env_var]


# ── Store ─────────────────────────────────────────────────────────────────────

def get_store(store_id):
    r = get_table('STORES_TABLE').get_item(Key={'store_id': store_id})
    return r.get('Item')


def list_stores():
    r = get_table('STORES_TABLE').scan()
    return r['Items']


def put_store(store_data):
    get_table('STORES_TABLE').put_item(Item=store_data)


def delete_store(store_id):
    get_table('STORES_TABLE').delete_item(Key={'store_id': store_id})
    # Also delete associated zones
    zones = get_zones(store_id)
    for z in zones:
        delete_zone(store_id, z['zone_id'])


# ── Zones ─────────────────────────────────────────────────────────────────────

def get_zones(store_id):
    r = get_table('ZONES_TABLE').query(
        KeyConditionExpression=Key('store_id').eq(store_id)
    )
    return r['Items']


def put_zone(store_id, zone_data):
    get_table('ZONES_TABLE').put_item(Item={
        'store_id': store_id,
        **zone_data,
    })


def delete_zone(store_id, zone_id):
    get_table('ZONES_TABLE').delete_item(Key={
        'store_id': store_id,
        'zone_id': zone_id,
    })


# ── SKUs ──────────────────────────────────────────────────────────────────────

def get_all_skus():
    r = get_table('SKUS_TABLE').scan()
    return r['Items']


def put_sku(sku_data):
    sid = sku_data['sku_id']
    existing = get_table('SKUS_TABLE').get_item(Key={'sku_id': sid}).get('Item', {})
    existing.update(sku_data)
    get_table('SKUS_TABLE').put_item(Item=existing)


def delete_sku(sku_id):
    get_table('SKUS_TABLE').delete_item(Key={'sku_id': sku_id})


# ── Orders ────────────────────────────────────────────────────────────────────

def get_orders_for_store(store_id):
    items, kwargs = [], {
        'KeyConditionExpression': Key('store_id').eq(store_id)
    }
    while True:
        r = get_table('ORDERS_TABLE').query(**kwargs)
        items.extend(r['Items'])
        if 'LastEvaluatedKey' not in r:
            break
        kwargs['ExclusiveStartKey'] = r['LastEvaluatedKey']
    return items


def batch_put_orders(store_id, orders):
    with get_table('ORDERS_TABLE').batch_writer() as batch:
        for o in orders:
            batch.put_item(Item={
                'store_id': store_id,
                'date_bill_cat': f"{o['date']}#{o['bill_no']}#{o['cat_id']}",
                'cat_id': o['cat_id'],
                'order_date': o['date'],
                'bill_no': o['bill_no'],
                'sku_id': o['sku_id'],
                'units_sold': int(o['units_sold']),
                'upload_batch_id': o.get('upload_batch_id', '')
            })


# ── Footfall ──────────────────────────────────────────────────────────────────

def get_footfall(store_id):
    r = get_table('FOOTFALL_TABLE').query(
        KeyConditionExpression=Key('store_id').eq(store_id)
    )
    return r['Items']


def put_footfall(store_id, week_start, weekly_count, entered_by=''):
    get_table('FOOTFALL_TABLE').put_item(Item={
        'store_id': store_id,
        'week_start': week_start,
        'weekly_count': int(weekly_count),
        'entered_by': entered_by
    })


# ── Upload Batches ────────────────────────────────────────────────────────────

def put_batch(store_id, batch_data):
    from datetime import datetime
    get_table('BATCHES_TABLE').put_item(Item={
        'store_id': store_id,
        'timestamp': datetime.utcnow().isoformat(),
        **batch_data
    })


def get_batches(store_id):
    r = get_table('BATCHES_TABLE').query(
        KeyConditionExpression=Key('store_id').eq(store_id),
        ScanIndexForward=False,
        Limit=20
    )
    return r['Items']


# ── Layouts ───────────────────────────────────────────────────────────────────

def put_layout(store_id, layout_data):
    from datetime import datetime
    get_table('LAYOUTS_TABLE').put_item(Item={
        'store_id': store_id,
        'timestamp': datetime.utcnow().isoformat(),
        **layout_data
    })


def get_layouts(store_id):
    r = get_table('LAYOUTS_TABLE').query(
        KeyConditionExpression=Key('store_id').eq(store_id),
        ScanIndexForward=False,
        Limit=10
    )
    return r['Items']


# ── ML Params ─────────────────────────────────────────────────────────────────

def get_ml_params(store_id, param_type):
    r = get_table('ML_PARAMS_TABLE').get_item(Key={
        'store_id': store_id,
        'param_type': param_type,
    })
    return r.get('Item')


def put_ml_params(store_id, param_type, data):
    get_table('ML_PARAMS_TABLE').put_item(Item={
        'store_id': store_id,
        'param_type': param_type,
        **data,
    })


# ── Misc ──────────────────────────────────────────────────────────────────────

def get_anthropic_key():
    return os.environ.get('ANTHROPIC_API_KEY', '')
