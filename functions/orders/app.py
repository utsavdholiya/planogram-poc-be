import json
import sys
import csv
import io
import uuid

from collections import defaultdict

sys.path.insert(0, '/opt/python')
from db import get_all_skus, get_store, batch_put_orders, put_batch, get_batches, get_orders_for_store

REQUIRED_COLS = {'bill_no', 'date', 'store_id', 'cat_id', 'sku_id', 'units_sold'}


def handler(event, context):
    path = event.get('rawPath', '')
    method = event.get('requestContext', {}).get('http', {}).get('method', 'GET')
    if '/upload' in path and method == 'POST':
        return _upload(event)
    elif '/manual' in path and method == 'POST':
        return _manual(event)
    elif '/summary' in path and method == 'GET':
        return _summary(event)
    elif '/analytics' in path and method == 'GET':
        return _analytics(event)
    elif '/history' in path and method == 'GET':
        return _history(event)
    return _err(404, 'Not found')


def _upload(event):
    try:
        body = json.loads(event.get('body') or '{}')
        store_id = body.get('store_id')
        csv_data = body.get('csv_data')
        if not store_id or not csv_data:
            return _err(400, 'store_id and csv_data required')

        store = get_store(store_id)
        if not store:
            return _err(404, f'Store {store_id} not found')

        skus = get_all_skus()
        valid_skus = {s['sku_id'] for s in skus}
        valid_cats = {s['cat_id'] for s in skus}

        reader = csv.DictReader(io.StringIO(csv_data))
        headers = set(reader.fieldnames or [])
        if not REQUIRED_COLS.issubset(headers):
            missing = REQUIRED_COLS - headers
            return _err(400, f'Missing CSV columns: {missing}')

        batch_id = str(uuid.uuid4())
        valid_rows, rejected = [], 0

        for row in reader:
            if row['store_id'] != store_id:
                rejected += 1
                continue
            if row['sku_id'] not in valid_skus:
                rejected += 1
                continue
            if row['cat_id'] not in valid_cats:
                rejected += 1
                continue
            if not row['bill_no'] or not row['date']:
                rejected += 1
                continue
            try:
                int(row['units_sold'])
            except (ValueError, TypeError):
                rejected += 1
                continue
            row['upload_batch_id'] = batch_id
            valid_rows.append(row)

        if valid_rows:
            batch_put_orders(store_id, valid_rows)

        dates = [r['date'] for r in valid_rows]
        batch_record = {
            'batch_id': batch_id,
            'store_id': store_id,
            'filename': body.get('filename', 'upload.csv'),
            'rows_uploaded': len(valid_rows),
            'rows_rejected': rejected,
            'date_range_from': min(dates) if dates else None,
            'date_range_to': max(dates) if dates else None,
            'status': 'success'
        }
        put_batch(store_id, batch_record)

        cats_found = list({r['cat_id'] for r in valid_rows})
        return _ok({
            'batch_id': batch_id,
            'rows_inserted': len(valid_rows),
            'rows_rejected': rejected,
            'date_range_from': min(dates) if dates else None,
            'date_range_to': max(dates) if dates else None,
            'categories_found': cats_found
        })
    except Exception as e:
        return _err(500, str(e))


def _manual(event):
    try:
        body = json.loads(event.get('body') or '{}')
        store_id = body.get('store_id')
        orders = body.get('orders', [])
        if not store_id or not orders:
            return _err(400, 'store_id and orders array required')

        skus = get_all_skus()
        valid_skus = {s['sku_id'] for s in skus}
        batch_id = str(uuid.uuid4())
        valid_rows, rejected = [], 0

        for o in orders:
            if o.get('sku_id') not in valid_skus:
                rejected += 1
                continue
            o['upload_batch_id'] = batch_id
            valid_rows.append(o)

        if valid_rows:
            batch_put_orders(store_id, valid_rows)

        return _ok({
            'batch_id': batch_id,
            'rows_inserted': len(valid_rows),
            'rows_rejected': rejected
        })
    except Exception as e:
        return _err(500, str(e))


def _summary(event):
    from db import get_orders_for_store
    try:
        qs = event.get('queryStringParameters') or {}
        store_id = qs.get('store_id')
        if not store_id:
            return _err(400, 'store_id required')
        orders = get_orders_for_store(store_id)
        if not orders:
            return _ok({
                'total_bills': 0,
                'date_range_from': None,
                'date_range_to': None,
                'categories': [],
                'total_rows': 0
            })
        bills = {o['bill_no'] for o in orders}
        dates = [o['order_date'] for o in orders]
        cats = list({o['cat_id'] for o in orders})
        return _ok({
            'total_bills': len(bills),
            'date_range_from': min(dates),
            'date_range_to': max(dates),
            'categories': cats,
            'total_rows': len(orders)
        })
    except Exception as e:
        return _err(500, str(e))


def _history(event):
    try:
        qs = event.get('queryStringParameters') or {}
        store_id = qs.get('store_id')
        if not store_id:
            return _err(400, 'store_id required')
        return _ok({'batches': get_batches(store_id)})
    except Exception as e:
        return _err(500, str(e))


def _analytics(event):
    try:
        qs = event.get('queryStringParameters') or {}
        store_id = qs.get('store_id')
        if not store_id:
            return _err(400, 'store_id required')

        orders = get_orders_for_store(store_id)
        skus = get_all_skus()
        sku_map = {s['sku_id']: s for s in skus}

        # Category name lookup from SKUs
        cat_names = {}
        for s in skus:
            cid = s.get('cat_id', '')
            if cid and cid not in cat_names:
                cat_names[cid] = s.get('cat_name', cid)

        # Aggregate by month + category
        cat_agg = defaultdict(int)
        sku_agg = defaultdict(int)

        for o in orders:
            date_str = o.get('order_date', '')
            if len(date_str) >= 7:
                month = date_str[:7]  # YYYY-MM
            else:
                continue
            cat_id = o.get('cat_id', '')
            sku_id = o.get('sku_id', '')
            units = int(o.get('units_sold', 0))

            cat_agg[(month, cat_id)] += units
            sku_agg[(month, sku_id)] += units

        by_category = []
        for (month, cat_id), units in sorted(cat_agg.items()):
            by_category.append({
                'month': month,
                'cat_id': cat_id,
                'cat_name': cat_names.get(cat_id, cat_id),
                'units': units,
            })

        by_sku = []
        for (month, sku_id), units in sorted(sku_agg.items()):
            sku_info = sku_map.get(sku_id, {})
            by_sku.append({
                'month': month,
                'sku_id': sku_id,
                'sku_name': sku_info.get('sku_name', sku_id),
                'cat_id': sku_info.get('cat_id', ''),
                'units': units,
            })

        return _ok({'by_category': by_category, 'by_sku': by_sku})
    except Exception as e:
        return _err(500, str(e))


def _ok(b):
    return {
        'statusCode': 200,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*'
        },
        'body': json.dumps(b, default=str)
    }


def _err(c, m):
    return {
        'statusCode': c,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*'
        },
        'body': json.dumps({'error': m})
    }
