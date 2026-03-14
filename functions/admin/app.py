import json
import db


def resp(status, body):
    return {
        'statusCode': status,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
        },
        'body': json.dumps(body, default=str),
    }


def handler(event, context):
    method = event.get('requestContext', {}).get('http', {}).get('method', 'GET')
    path = event.get('rawPath', '') or event.get('requestContext', {}).get('http', {}).get('path', '')
    # Strip stage prefix (e.g. /v1)
    for prefix in ['/v1', '/v2']:
        if path.startswith(prefix):
            path = path[len(prefix):]
            break

    qs = event.get('queryStringParameters') or {}
    body = {}
    if event.get('body'):
        try:
            body = json.loads(event['body'])
        except (json.JSONDecodeError, TypeError):
            return resp(400, {'error': 'Invalid JSON body'})

    try:
        # ── Stores ──────────────────────────────────────────────────────
        if path == '/admin/stores':
            if method == 'GET':
                stores = db.list_stores()
                return resp(200, stores)

            if method in ('POST', 'PUT'):
                if not body.get('store_id'):
                    return resp(400, {'error': 'store_id is required'})
                db.put_store(body)
                return resp(200, {'message': 'Store saved', 'store_id': body['store_id']})

            if method == 'DELETE':
                store_id = qs.get('store_id')
                if not store_id:
                    return resp(400, {'error': 'store_id query param required'})
                db.delete_store(store_id)
                return resp(200, {'message': 'Store deleted', 'store_id': store_id})

        # ── Zones ───────────────────────────────────────────────────────
        if path == '/admin/zones':
            if method == 'GET':
                store_id = qs.get('store_id')
                if not store_id:
                    return resp(400, {'error': 'store_id query param required'})
                zones = db.get_zones(store_id)
                return resp(200, zones)

            if method in ('POST', 'PUT'):
                store_id = body.get('store_id')
                if not store_id or not body.get('zone_id'):
                    return resp(400, {'error': 'store_id and zone_id are required'})
                db.put_zone(store_id, body)
                return resp(200, {'message': 'Zone saved', 'zone_id': body['zone_id']})

            if method == 'DELETE':
                store_id = qs.get('store_id')
                zone_id = qs.get('zone_id')
                if not store_id or not zone_id:
                    return resp(400, {'error': 'store_id and zone_id query params required'})
                db.delete_zone(store_id, zone_id)
                return resp(200, {'message': 'Zone deleted', 'zone_id': zone_id})

        # ── SKUs ────────────────────────────────────────────────────────
        if path == '/admin/skus':
            if method == 'GET':
                skus = db.get_all_skus()
                return resp(200, skus)

            if method == 'PUT':
                if not body.get('sku_id'):
                    return resp(400, {'error': 'sku_id is required'})
                db.put_sku(body)
                return resp(200, {'message': 'SKU updated', 'sku_id': body['sku_id']})

        return resp(404, {'error': f'Not found: {method} {path}'})

    except Exception as e:
        return resp(500, {'error': str(e)})
