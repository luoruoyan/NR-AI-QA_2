"""Frozen plans and explicit resource accounting for LDPC experiments."""
from copy import deepcopy
from nr_ai_qa.qa.runner import validate_case
from nr_ai_qa.regression.provenance import digest


def validate_budget(max_cases, max_seconds, max_rounds, max_tb, max_llm_calls):
    limits = ((max_cases, 50), (max_seconds, 900), (max_rounds, 3),
              (max_tb, 256), (max_llm_calls, 10))
    if any(type(value) is not int or value < 0 or value > maximum for value, maximum in limits):
        raise ValueError('Budget outside the authorized limits')
    return True


def freeze_plan(identity, round_id, cases):
    if not isinstance(round_id, int) or round_id < 1 or not cases:
        raise ValueError('Invalid round')
    entries = []
    for raw in cases:
        case = validate_case(raw).model_dump(mode='json')
        entries.append({'case_id': case['case_id'], 'input': case, 'input_sha256': digest(case),
                        'outcome_policy': 'STANDALONE_RV_OBSERVATIONAL' if case['test_type'] == 'rv' and case['rv'] != 0 else 'REGISTERED_CASE_POLICY'})
    if len({entry['case_id'] for entry in entries}) != len(entries):
        raise ValueError('Duplicate case ID')
    plan = {'identity': deepcopy(identity), 'round': round_id, 'cases': entries}
    plan['plan_sha256'] = digest(plan)
    return plan


def check_plan(plan, identity):
    source = deepcopy(plan)
    expected = source.pop('plan_sha256', None)
    if expected != digest(source) or source.get('identity') != identity:
        raise ValueError('Plan or identity mismatch')
    entries = source.get('cases', [])
    if not entries or len({entry['case_id'] for entry in entries}) != len(entries):
        raise ValueError('Invalid case list')
    cases = []
    for entry in entries:
        case = validate_case(entry['input']).model_dump(mode='json')
        policy = 'STANDALONE_RV_OBSERVATIONAL' if case['test_type'] == 'rv' and case['rv'] != 0 else 'REGISTERED_CASE_POLICY'
        if entry.get('outcome_policy') != policy or entry['case_id'] != case['case_id'] or entry['input_sha256'] != digest(case):
            raise ValueError('Plan input binding mismatch')
        cases.append(case)
    return cases


def reserve_plan(ledger, plan, identity):
    """Reserve conservative slots for a frozen batch before dispatch.

    Faults use clean and injected paths; AWGN reserves every declared frame.
    A reserved attempt is not refunded when execution status is unknown.
    """
    cases = check_plan(plan, identity)
    entries = []
    for case in cases:
        slots = case['samples'] if case['test_type'] == 'awgn' else (2 if case['test_type'] == 'fault' else 1)
        attempt_id = 'ATT-' + digest({'plan_sha256': plan['plan_sha256'], 'case_id': case['case_id']})[:32]
        entries.append((attempt_id, case['case_id'], plan['plan_sha256'], slots, digest(case), 0))
    ledger.reserve_batch(entries)
    return [entry[0] for entry in entries]


def validate_requested_plan(request, plan, identity, bundle, max_cases, max_seconds, max_llm_calls):
    """Validate a prepared request against current inputs; this is not user authorization."""
    if request.get('status') != 'READY_FOR_GPU_AUTHORIZATION':
        raise ValueError('Request is not host-qualified')
    requested_identity = plan.get('identity', {})
    cases = check_plan(plan, requested_identity)
    if request.get('run_id') != requested_identity.get('run_id'):
        raise ValueError('Request run ID mismatch')
    for key in ('source_sha256', 'oracle_sha256', 'model_sha256', 'candidate_pool_sha256',
                'policy_sha256', 'sdk_commit'):
        if not requested_identity.get(key) or requested_identity[key] != identity.get(key):
            raise ValueError('Request identity mismatch: ' + key)
        if key in request and request[key] != requested_identity[key]:
            raise ValueError('Request claim mismatch: ' + key)
    if (request.get('plan_sha256') != plan['plan_sha256'] or
            request.get('case_inputs') != cases or
            request.get('case_ids') != [case['case_id'] for case in cases]):
        raise ValueError('Requested cases or plan mismatch')
    if (type(request.get('requested_new_case_count')) is not int or
            request['requested_new_case_count'] != len(cases) or
            type(request.get('requested_gpu_seconds')) is not int or
            type(request.get('max_llm_calls')) is not int or
            max_cases > request['requested_new_case_count'] or
            max_seconds > request['requested_gpu_seconds'] or
            max_llm_calls > request['max_llm_calls']):
        raise ValueError('Request budget mismatch')
    if (digest(bundle['model']) != identity['model_sha256'] or
            digest(bundle['candidates']) != identity['candidate_pool_sha256']):
        raise ValueError('Current model or candidate pool mismatch')
    from nr_ai_qa.ldpc.model import verify_selection
    candidate_map = {row['candidate_id']: row for row in bundle['candidates']}
    ids = request['case_ids']
    verify_selection(bundle, ids)
    if any(candidate_map[c['case_id']]['input_parameters'] != c for c in cases):
        raise ValueError('Requested input differs from registered candidate')
    return ids
