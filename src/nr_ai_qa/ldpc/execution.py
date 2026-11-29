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
