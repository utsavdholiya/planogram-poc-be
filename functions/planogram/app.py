import json
import sys

sys.path.insert(0, '/opt/python')
from db import get_store, get_zones, get_all_skus, put_layout, get_layouts, get_anthropic_key
from calculator import calculate_all_params
from rule_engine import decide_placements
from scoring_engine import score_layout

# Toggle: set to True for WITH LLM, False for NO LLM
USE_LLM = True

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
    try:
        body = json.loads(event.get('body') or '{}')
        store_id = body.get('store_id')
        if not store_id:
            return _err(400, 'store_id required')
        for f in ['business_objective', 'season']:
            if not body.get(f):
                return _err(400, f'{f} required')

        store = get_store(store_id)
        if not store:
            return _err(404, f'Store {store_id} not found')
        zones = get_zones(store_id)
        skus = get_all_skus()

        derived = calculate_all_params(store_id, skus)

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
        scores = score_layout(placement['layout'], zones, skus, derived, config)

        if USE_LLM:
            api_key = get_anthropic_key()
            explanations = generate_explanations(
                placement['layout'], placement['placement_reasons'],
                scores, derived, config, zones, skus, api_key
            )
        else:
            explanations = generate_explanations(
                placement['layout'], placement['placement_reasons'],
                scores, derived, config, zones, skus
            )

        return _ok({
            'layout': placement['layout'],
            'placement_reasons': placement['placement_reasons'],
            'scores': scores,
            'explanations': explanations,
            'derived_params': derived,
            'config': config
        })

    except ValueError as e:
        return _err(422, str(e))
    except Exception as e:
        print(f'ERROR /generate: {e}')
        return _err(500, str(e))


def _score(event):
    try:
        body = json.loads(event.get('body') or '{}')
        store_id = body.get('store_id')
        layout = body.get('layout')
        if not store_id or not layout:
            return _err(400, 'store_id and layout required')
        zones = get_zones(store_id)
        skus = get_all_skus()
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
