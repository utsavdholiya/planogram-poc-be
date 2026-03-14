import boto3
import os
import json
from boto3.dynamodb.conditions import Key, Attr

TABLE_NAME = os.environ.get('TABLE_NAME', 'planogram-poc')
_table = None


def get_table():
    global _table
    if _table is None:
        _table = boto3.resource('dynamodb').Table(TABLE_NAME)
    return _table


# Key builders
def store_pk(store_id):
    return f"STORE#{store_id}"


def sku_pk(sku_id):
    return f"SKU#{sku_id}"


def order_pk(store_id):
    return f"ORDER#{store_id}"


def footfall_pk(store_id):
    return f"FOOTFALL#{store_id}"


def batch_pk(store_id):
    return f"BATCH#{store_id}"


def layout_pk(store_id):
    return f"LAYOUT#{store_id}"


# Store
def get_store(store_id):
    r = get_table().get_item(Key={'PK': store_pk(store_id), 'SK': 'META'})
    return r.get('Item')


def get_zones(store_id):
    r = get_table().query(
        KeyConditionExpression=Key('PK').eq(store_pk(store_id)) & Key('SK').begins_with('ZONE#')
    )
    return r['Items']


# SKUs
def get_all_skus():
    r = get_table().scan(
        FilterExpression=Attr('PK').begins_with('SKU#') & Attr('SK').eq('META')
    )
    return r['Items']


# Orders — paginated full scan for store
def get_orders_for_store(store_id):
    items, kwargs = [], {
        'KeyConditionExpression': Key('PK').eq(order_pk(store_id))
    }
    while True:
        r = get_table().query(**kwargs)
        items.extend(r['Items'])
        if 'LastEvaluatedKey' not in r:
            break
        kwargs['ExclusiveStartKey'] = r['LastEvaluatedKey']
    return items


# Orders — batch write
def batch_put_orders(store_id, orders):
    with get_table().batch_writer() as batch:
        for o in orders:
            batch.put_item(Item={
                'PK': order_pk(store_id),
                'SK': f"{o['date']}#{o['bill_no']}#{o['cat_id']}",
                'GSI1PK': o['cat_id'],
                'GSI1SK': o['date'],
                'store_id': store_id,
                'bill_no': o['bill_no'],
                'order_date': o['date'],
                'cat_id': o['cat_id'],
                'sku_id': o['sku_id'],
                'units_sold': int(o['units_sold']),
                'upload_batch_id': o.get('upload_batch_id', '')
            })


# Footfall
def get_footfall(store_id):
    r = get_table().query(
        KeyConditionExpression=Key('PK').eq(footfall_pk(store_id))
    )
    return r['Items']


def put_footfall(store_id, week_start, weekly_count, entered_by=''):
    get_table().put_item(Item={
        'PK': footfall_pk(store_id),
        'SK': week_start,
        'weekly_count': int(weekly_count),
        'entered_by': entered_by
    })


# Upload batches
def put_batch(store_id, batch_data):
    from datetime import datetime
    get_table().put_item(Item={
        'PK': batch_pk(store_id),
        'SK': datetime.utcnow().isoformat(),
        **batch_data
    })


def get_batches(store_id):
    r = get_table().query(
        KeyConditionExpression=Key('PK').eq(batch_pk(store_id)),
        ScanIndexForward=False,
        Limit=20
    )
    return r['Items']


# Layouts
def put_layout(store_id, layout_data):
    from datetime import datetime
    get_table().put_item(Item={
        'PK': layout_pk(store_id),
        'SK': datetime.utcnow().isoformat(),
        **layout_data
    })


def get_layouts(store_id):
    r = get_table().query(
        KeyConditionExpression=Key('PK').eq(layout_pk(store_id)),
        ScanIndexForward=False,
        Limit=10
    )
    return r['Items']



# ── Admin CRUD ──────────────────────────────────────────────────────────────

def list_stores():
    r = get_table().scan(
        FilterExpression=Attr('PK').begins_with('STORE#') & Attr('SK').eq('META')
    )
    return r['Items']


def put_store(store_data):
    sid = store_data['store_id']
    get_table().put_item(Item={
        'PK': store_pk(sid),
        'SK': 'META',
        **store_data,
    })


def delete_store(store_id):
    table = get_table()
    r = table.query(
        KeyConditionExpression=Key('PK').eq(store_pk(store_id))
    )
    with table.batch_writer() as batch:
        for item in r['Items']:
            batch.delete_item(Key={'PK': item['PK'], 'SK': item['SK']})


def put_zone(store_id, zone_data):
    zid = zone_data['zone_id']
    get_table().put_item(Item={
        'PK': store_pk(store_id),
        'SK': f'ZONE#{zid}',
        'store_id': store_id,
        **zone_data,
    })


def delete_zone(store_id, zone_id):
    get_table().delete_item(Key={
        'PK': store_pk(store_id),
        'SK': f'ZONE#{zone_id}',
    })


def put_sku(sku_data):
    sid = sku_data['sku_id']
    existing = get_table().get_item(Key={'PK': sku_pk(sid), 'SK': 'META'}).get('Item', {})
    existing.update(sku_data)
    existing['PK'] = sku_pk(sid)
    existing['SK'] = 'META'
    get_table().put_item(Item=existing)


def delete_sku(sku_id):
    get_table().delete_item(Key={
        'PK': sku_pk(sku_id),
        'SK': 'META',
    })


def get_anthropic_key():
    return os.environ.get('ANTHROPIC_API_KEY', '')
