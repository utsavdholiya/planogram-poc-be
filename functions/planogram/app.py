import json
import sys

sys.path.insert(0, '/opt/python')
from db import get_store, get_zones, get_all_skus, put_layout, get_layouts, get_anthropic_key
from calculator import calculate_all_params, _dejson
from rule_engine import decide_placements
from scoring_engine import score_layout

# Toggle: set to True for WITH LLM, False for NO LLM
USE_LLM = False

if USE_LLM:
    from claude_service import generate_explanations
else:
    from explanation_engine import generate_explanations


def handler(event, context):
    path = event.get('rawPath', '')
    method = event.get('requestContext', {}).get('http', {}).get('method', 'GET')
    if '/generate' in path and method == 'POST':
        return _generate(event)
    elif '/score' in path and method == 'POST':
        return _score(event)
    elif '/save' in path and method == 'POST':
        return _save(event)
    elif '/saved' in path and method == 'GET':
        return _saved(event)
    return _err(404, 'Not found')


def _generate(event):
    import time
    try:
        t0 = time.time()
        body = json.loads(event.get('body') or '{}')
        store_id = body.get('store_id')
        print(f'[generate] store_id={store_id} body_keys={list(body.keys())}')

        if not store_id:
            return _err(400, 'store_id required')
        for f in ['business_objective', 'season']:
            if not body.get(f):
                return _err(400, f'{f} required')

        store = get_store(store_id)
        if not store:
            return _err(404, f'Store {store_id} not found')
        print(f'[generate] store loaded: {store.get("store_name")} ({time.time()-t0:.2f}s)')

        zones = _dejson(get_zones(store_id))
        skus = _dejson(get_all_skus())
        print(f'[generate] zones={len(zones)} skus={len(skus)} ({time.time()-t0:.2f}s)')

        derived = calculate_all_params(store_id, skus)
        print(f'[generate] calculator done. bills={derived["scoring_params"]["total_bills_analysed"]} ({time.time()-t0:.2f}s)')

        config = {
            'store_id': store_id,
            'store_name': store.get('store_name'),
            'sq_ft': store.get('sq_ft'),
            'business_objective': body['business_objective'],
            'season': body['season'],
            'campaign': body.get('campaign'),
            'priority_skus': body.get('priority_skus', [])
        }

        placement = decide_placements(zones, skus, derived, config)
        skipped = placement.get('skipped_skus', [])
        print(f'[generate] placement done. zones_filled={len(placement["layout"])} skipped={len(skipped)} ({time.time()-t0:.2f}s)')

        scores = score_layout(placement['layout'], zones, skus, derived, config)
        print(f'[generate] scoring done. overall={scores["overall"]} ({time.time()-t0:.2f}s)')

        if USE_LLM:
            api_key = get_anthropic_key()
            print(f'[generate] calling Claude API (USE_LLM=True) key_len={len(api_key)} ({time.time()-t0:.2f}s)')
            explanations = generate_explanations(
                placement['layout'], placement['placement_reasons'],
                scores, derived, config, zones, skus, api_key
            )
            print(f'[generate] Claude API done ({time.time()-t0:.2f}s)')
        else:
            print(f'[generate] using local explanation engine (USE_LLM=False)')
            explanations = generate_explanations(
                placement['layout'], placement['placement_reasons'],
                scores, derived, config, zones, skus
            )
            print(f'[generate] explanations done ({time.time()-t0:.2f}s)')

        print(f'[generate] SUCCESS total={time.time()-t0:.2f}s')
        return _ok({
            'layout': placement['layout'],
            'placement_reasons': placement['placement_reasons'],
            'skipped_skus': skipped,
            'scores': scores,
            'explanations': explanations,
            'derived_params': derived,
            'config': config
        })

    except ValueError as e:
        print(f'[generate] ValueError: {e}')
        return _err(422, str(e))
    except Exception as e:
        import traceback
        print(f'[generate] ERROR: {e}')
        print(f'[generate] TRACEBACK:\n{traceback.format_exc()}')
        return _err(500, str(e))


def _score(event):
    try:
        body = json.loads(event.get('body') or '{}')
        store_id = body.get('store_id')
        layout = body.get('layout')
        if not store_id or not layout:
            return _err(400, 'store_id and layout required')
        zones = _dejson(get_zones(store_id))
        skus = _dejson(get_all_skus())
        derived = calculate_all_params(store_id, skus)
        config = {
            'business_objective': body.get('business_objective', 'balanced'),
            'season': body.get('season', 'neutral'),
            'campaign': body.get('campaign'),
            'priority_skus': body.get('priority_skus', [])
        }
        return _ok(score_layout(layout, zones, skus, derived, config))
    except ValueError as e:
        return _err(422, str(e))
    except Exception as e:
        return _err(500, str(e))


def _save(event):
    try:
        body = json.loads(event.get('body') or '{}')
        store_id = body.get('store_id')
        if not store_id:
            return _err(400, 'store_id required')
        put_layout(store_id, body)
        return _ok({'saved': True})
    except Exception as e:
        return _err(500, str(e))


def _saved(event):
    try:
        qs = event.get('queryStringParameters') or {}
        store_id = qs.get('store_id')
        if not store_id:
            return _err(400, 'store_id required')
        return _ok({'layouts': get_layouts(store_id)})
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
