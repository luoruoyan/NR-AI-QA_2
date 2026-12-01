"""LDPC change impact and conservative result comparability."""

from nr_ai_qa.ldpc.execution import freeze_plan
from nr_ai_qa.ldpc.model import verify_candidate
from nr_ai_qa.regression.provenance import digest
from nr_ai_qa.regression.selector import approved_candidates


def change_plan(bundle, *, synthetic_paths):
    known = {'src/nr_ai_qa/adapters/ldpc_adapter.py': ['R-BG', 'R-SEG', 'R-RM', 'R-CRC'],
             'src/nr_ai_qa/qa/oracle.py': ['R-BG', 'R-SEG', 'R-RM', 'R-CRC']}
    unknown = sorted(set(synthetic_paths) - set(known))
    return {'source': 'SYNTHETIC_CHANGE_SCENARIO', 'paths': synthetic_paths,
            'status': 'IMPACT_REVIEW_REQUIRED' if unknown else 'SCENARIO_PLANNED',
            'unmapped': unknown, 'affected_requirements': sorted({r for p in synthetic_paths for r in known.get(p, [])}),
            'mandatory_cases': ['GOLD-QPSK', 'GOLD-BG1'] if not unknown else []}


def compare_ldpc(before, after):
    if before is None:
        return {'status': 'NO_BASELINE'}
    if not before.get('source_sha256') or not after.get('source_sha256'):
        return {'status': 'INCOMPARABLE', 'reason': 'Source provenance missing'}
    for key in ('source_sha256', 'input_sha256', 'oracle_sha256', 'sdk_commit'):
        if before.get(key) != after.get(key):
            return {'status': 'INCOMPARABLE', 'reason': key + ' differs'}
    return {'status': 'UNCHANGED' if before['result'] == after['result'] else 'BEHAVIOR_CHANGED_REVIEW_REQUIRED'}


def plan_formal_regression(bundle, synthetic_paths, bank, identity, max_cases):
    """Plan a declared synthetic change; independent spec mappings verify requirements."""
    if type(max_cases) is not int or max_cases < 0:
        raise ValueError('Invalid regression budget')
    impact = change_plan(bundle, synthetic_paths=synthetic_paths)
    if not synthetic_paths or impact['status'] != 'SCENARIO_PLANNED':
        return {'status':'IMPACT_REVIEW_REQUIRED', 'impact':impact, 'frozen_plan':None}
    pool = {c['candidate_id']: c for c in bundle['candidates']}
    if len(pool) != len(bundle['candidates']):
        raise ValueError('Duplicate candidate')
    available_oracles = {name for c in pool.values() for name in c['expected_oracles']}
    approved = approved_candidates(bank, {'category':'PHY_COMPONENT_CHANGE'}, available_oracles)
    ids = list(impact['mandatory_cases'])
    bindings = []
    for item in approved:
        cid = item['test_case']['case_id']
        if cid not in pool or pool[cid]['input_parameters'] != item['test_case']:
            raise ValueError('Approved input is not a registered case')
        if not set(item['required_oracle_ids']) <= set(pool[cid]['expected_oracles']):
            raise ValueError('Approved case requires an unsupported oracle')
        if cid not in ids:
            ids.append(cid)
        bindings.append({'regression_id':item['regression_id'], 'revision':item['regression_revision'],
                         'candidate_sha256':item['candidate_sha256'], 'review_sha256':digest(item['review'])})
    pending = [x['regression_id'] for x in bank if x.get('review_status') == 'PENDING_REVIEW']
    if len(ids) > max_cases or any(cid not in pool for cid in ids):
        return {'status':'PLAN_BLOCKED', 'impact':impact, 'selected_case_ids':[],
                'unapproved_relevant_candidates':pending, 'frozen_plan':None}
    for cid in ids:
        verify_candidate(pool[cid])
        if not pool[cid]['expected_oracles']:
            raise ValueError('Required oracle missing')
    # Requirement-to-case membership comes from the spec registry, not planner claims.
    from nr_ai_qa.qa.runner import ROOT, read_yaml
    requirements = read_yaml(ROOT / 'specs/ldpc_requirements.yaml')['requirements']
    mapping = {row['requirement_id']: set(row['test_case_ids']) for row in requirements}
    uncovered = [req for req in impact['affected_requirements'] if not (set(ids) & mapping.get(req, set()))]
    if uncovered:
        return {'status':'PLAN_BLOCKED', 'impact':impact, 'selected_case_ids':ids,
                'uncovered_requirements':uncovered, 'frozen_plan':None}
    plan = freeze_plan(identity, 1, [pool[cid]['input_parameters'] for cid in ids])
    plan['regression_binding'] = {'source':'SYNTHETIC_CHANGE_SCENARIO', 'change_sha256':digest(impact),
                                  'candidate_reviews':bindings}
    plan['plan_sha256'] = digest({k:v for k,v in plan.items() if k != 'plan_sha256'})
    return {'status':'READY', 'impact':impact, 'selected_case_ids':ids, 'uncovered_requirements':[],
            'unapproved_relevant_candidates':pending, 'frozen_plan':plan}
