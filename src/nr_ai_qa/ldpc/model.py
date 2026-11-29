"""Declared LDPC obligations derived from complete, independently validated profiles."""
from itertools import combinations
from pathlib import Path
import copy
import json

from nr_ai_qa.qa.oracle import geometry
from nr_ai_qa.qa.runner import ROOT, load_profiles, read_yaml, validate_case

MODEL_PATH = ROOT / 'specs/coverage_models/ldpc.yaml'


def verify_candidate(record):
    case = validate_case(record['input_parameters'])
    geo = geometry(case.tb_size, case.code_rate)
    derived = {'bg': geo.bg, 'count': geo.count, 'k': geo.k, 'z': geo.z,
               'filler': geo.filler, 'g': case.g, 'rv': case.rv,
               'qm': case.mod_order, 'tb_size': case.tb_size,
               'mcs': case.mcs, 'input_dtype': 'uint8',
               'input_shape': [case.tb_size // 8]}
    expected = ('LEGAL_COMPONENT_ONLY' if case.test_type == 'bg_probe' else
                'LEGAL_CONTROLLED_FAULT' if case.test_type == 'fault' else 'LEGAL_SCHEDULED_TB')
    if record['candidate_id'] != case.case_id or record['legality_status'] != expected:
        raise ValueError('Case identity or mode mismatch')
    if record['derived_parameters'] != derived:
        raise ValueError('Derived geometry or input contract mismatch')
    return derived


def _matches(obligation, record, params=None):
    params = verify_candidate(record) if params is None else params
    predicate = obligation['predicate']
    if predicate.get('mode') and predicate['mode'] != record['legality_status']:
        return False
    if predicate.get('test_type') and predicate['test_type'] != record['input_parameters']['test_type']:
        return False
    if predicate.get('fault') and predicate['fault'] != record['input_parameters']['fault']:
        return False
    return all(params.get(key) == value for key, value in predicate.get('values', {}).items())


def verify_selection(bundle, ids):
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate selection')
    candidates = {record['candidate_id']: record for record in bundle['candidates']}
    if set(ids) - set(candidates):
        raise ValueError('Unknown selected case')
    checked = {cid: verify_candidate(candidates[cid]) for cid in ids}
    return sorted(ob['obligation_id'] for ob in bundle['obligations']
                  if any(_matches(ob, candidates[cid], checked[cid]) for cid in ids))


def select_batch(candidates, uncovered, limit, priority_ids=()):
    pending = set(uncovered)
    selected = []
    rank = {cid: pos for pos, cid in enumerate(priority_ids)}
    while pending and len(selected) < limit:
        available = [c for c in candidates if c['candidate_id'] not in selected]
        scored = [(len(pending & set(c['coverage_obligations'])),
                   -rank.get(c['candidate_id'], len(rank)),
                   -c['estimated_cost'], c['candidate_id']) for c in available]
        if not scored or max(scored)[0] == 0:
            break
        cid = max(scored)[-1]
        selected.append(cid)
        pending -= set(next(c for c in available if c['candidate_id'] == cid)['coverage_obligations'])
    return selected


def build_model():
    model = read_yaml(MODEL_PATH)
    requirements = read_yaml(ROOT / 'specs/ldpc_requirements.yaml')['requirements']
    requirements = [dict(r, release_version='17.13.0' if '17.13.0' in r['standard_version'] else r['standard_version'],
                         independent_oracle=r['oracle_type']) for r in requirements]
    candidates, rejected = [], []
    profiles = load_profiles()
    generated = {}
    for base in ('GOLD-QPSK', 'GOLD-BG1', 'SEG-BG1-TWO', 'SEG-BG2-TWO'):
        for rv in range(4):
            cid = f'GENERATED-{base}-RV{rv}'
            generated[cid] = dict(profiles[base], case_id=cid, rv=rv, test_type='rv')
    new_faults = [('F01-TB-CRC', 'GOLD-QPSK', 'tb_crc_bit_flip'),
                  ('F02-CB-CRC', 'SEG-BG2-TWO', 'cb_crc_bit_flip'),
                  ('F03-RV', 'GOLD-QPSK', 'rv_mismatch'),
                  ('F04-LLR-SIGN', 'GOLD-QPSK', 'llr_sign'),
                  ('F05-LLR-ZERO', 'GOLD-QPSK', 'llr_zero'),
                  ('F06-FILLER', 'GOLD-QPSK', 'filler_corruption'),
                  ('F07-CB-REORDER', 'SEG-BG2-TWO', 'cb_reorder'),
                  ('F08-SCRAMBLING', 'GOLD-QPSK', 'scrambling_mismatch')]
    for cid, parent, hook in new_faults:
        source = profiles[parent]
        generated[cid] = dict(source, case_id=cid, test_type='fault', expected_behavior='detect',
                              fault=hook, requirement_ids=source['requirement_ids'] + ['QA-FAULT'])
    profiles.update(generated)
    for case_id, raw in profiles.items():
        if raw['test_type'] == 'awgn' and raw.get('samples', 1) > 8:
            continue
        try:
            case = validate_case(raw)
            geo = geometry(case.tb_size, case.code_rate)
            derived = {'bg': geo.bg, 'count': geo.count, 'k': geo.k, 'z': geo.z,
                       'filler': geo.filler, 'g': case.g, 'rv': case.rv,
                       'qm': case.mod_order, 'tb_size': case.tb_size, 'mcs': case.mcs,
                       'input_dtype': 'uint8', 'input_shape': [case.tb_size // 8]}
            mode = ('LEGAL_COMPONENT_ONLY' if case.test_type == 'bg_probe' else
                    'LEGAL_CONTROLLED_FAULT' if case.test_type == 'fault' else 'LEGAL_SCHEDULED_TB')
            candidates.append({'candidate_id': case_id, 'scenario_id': case.test_type,
                'test_family': 'LDPC', 'input_parameters': case.model_dump(mode='json'),
                'derived_parameters': derived, 'legality_status': mode,
                'requirement_ids': case.requirement_ids, 'coverage_obligations': [],
                'expected_oracles': [], 'estimated_cost': 1, 'seed': case.seed})
        except ValueError as exc:
            rejected.append({'candidate_id': case_id, 'reason': str(exc), 'status': 'INVALID_INPUT'})
    obligations = copy.deepcopy(model['rule_obligations'])
    scheduled = [c for c in candidates if c['legality_status'] == 'LEGAL_SCHEDULED_TB'
                 and c['input_parameters']['test_type'] != 'awgn']
    for field in model['parameters']:
        for value in sorted({c['derived_parameters'][field] for c in scheduled}):
            obligations.append({'obligation_id': f'PARAM-{field}-{value}', 'category': 'PARAMETER',
                'requirement_id': 'R-RV' if field == 'rv' else 'R-SEG',
                'required_checks': ['native_geometry', 'crc_and_segmentation'],
                'predicate': {'mode': 'LEGAL_SCHEDULED_TB', 'values': {field: value}}})
    for category, key in [('PAIRWISE', 'pairs'), ('SELECTED_THREEWAY', 'triples')]:
        for fields in model[key]:
            for values in sorted({tuple(c['derived_parameters'][field] for field in fields) for c in scheduled}):
                predicate = dict(zip(fields, values))
                ident = '__'.join(f'{name}-{value}' for name, value in predicate.items())
                obligations.append({'obligation_id': f'{category}-{ident}', 'category': category,
                    'requirement_id': 'R-SEG',
                    'required_checks': ['native_geometry', 'crc_and_segmentation', 'rate_matching_bits', 'payload_recovered', 'tb_crc_pass'],
                    'predicate': {'mode': 'LEGAL_SCHEDULED_TB', 'values': predicate}})
    for fault in model['faults']:
        obligations.append({'obligation_id': 'FAULT-' + fault['fault_id'], 'category': 'FAULT',
            'requirement_id': 'QA-FAULT', 'required_checks': ['paired_fault_detection'],
            'predicate': {'mode': 'LEGAL_CONTROLLED_FAULT', 'fault': fault.get('hook', fault['fault_id'])},
            'support': fault['support']})
    for candidate in candidates:
        checked = verify_candidate(candidate)
        candidate['coverage_obligations'] = sorted(o['obligation_id'] for o in obligations if _matches(o, candidate, checked))
        candidate['expected_oracles'] = sorted({check for o in obligations if o['obligation_id'] in candidate['coverage_obligations'] for check in o['required_checks']})
    return {'model': model, 'requirements': requirements, 'candidates': candidates,
            'obligations': obligations, 'rejected': rejected,
            'infeasible': [{'status': 'INFEASIBLE', 'predicate': {'bg': 3}, 'reason': 'Only BG1 and BG2 exist in the declared domain'}]}
