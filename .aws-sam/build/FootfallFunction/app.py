import json
import sys

sys.path.insert(0, '/opt/python')
from db import put_footfall, get_footfall


def handler(event, context):
    method = event.get('requestContext', {}).get('http', {}).get('method', 'GET')
    if method == 'POST':
        return _write(event)
    return _read(event)


def _write(event):
    try:
        body = json.loads(event.get('body') or '{}')
        required = ['store_id', 'week_start', 'weekly_count']
        missing = [f for f in required if not body.get(f)]
        if missing:
            return _err(400, f'Missing fields: {missing}')
        put_footfall(
            body['store_id'],
            body['week_start'],
            int(body['weekly_count']),
            body.get('entered_by', '')
        )
        return _ok({'saved': True})
    except Exception as e:
        return _err(500, str(e))


def _read(event):
    try:
        qs = event.get('queryStringParameters') or {}
        store_id = qs.get('store_id')
        if not store_id:
            return _err(400, 'store_id required')
        return _ok({'footfall': get_footfall(store_id)})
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
