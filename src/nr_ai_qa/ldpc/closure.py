"""Host-only investigation and candidates for the declared LDPC coverage gaps."""
import hashlib
import json
from pathlib import Path
import numpy as np
from nr_ai_qa.ldpc.model import verify_candidate, verify_selection
from nr_ai_qa.qa.oracle import geometry, matched_indices, matched_reference, mcs_parameters, scheduled_tbs
from nr_ai_qa.qa.runner import ROOT, hash_array, load_profiles, validate_case
from nr_ai_qa.regression.provenance import digest

HISTORICAL = ROOT / 'reports/ldpc_v1/ldpc-final-20261129-verified-r2'


def build_closure_candidates(bundle):
    """Two legal alternatives retain A=288 and use a longer MCS0 allocation."""
    records = []
    q, rate = mcs_parameters(0)
    g = q * 10 * 120
    if scheduled_tbs(g, rate) != 288:
        raise ValueError('Independent TBS calculation does not support allocation')
    for rv in (1, 2):
        case_id = f'LDPC-CLOSURE-MCS0-RV{rv}'
        raw = dict(load_profiles()['GOLD-QPSK'], case_id=case_id, test_type='rv',
                   mcs=0, code_rate=rate, num_prbs=10, data_re_per_prb=120, rv=rv)
        case = validate_case(raw)
        geo = geometry(case.tb_size, case.code_rate)
        row = {'candidate_id': case_id, 'scenario_id': 'rv', 'test_family': 'LDPC',
               'input_parameters': case.model_dump(mode='json'), 'legality_status': 'LEGAL_SCHEDULED_TB',
               'derived_parameters': {'bg': geo.bg, 'count': geo.count, 'k': geo.k, 'z': geo.z,
                   'filler': geo.filler, 'g': case.g, 'rv': case.rv, 'qm': case.mod_order,
                   'tb_size': case.tb_size, 'mcs': case.mcs, 'input_dtype': 'uint8',
                   'input_shape': [case.tb_size // 8]},
               'requirement_ids': case.requirement_ids, 'coverage_obligations': [],
               'expected_oracles': [], 'estimated_cost': 1, 'seed': case.seed}
        verify_candidate(row)
        augmented = dict(bundle, candidates=bundle['candidates'] + [row])
        row['coverage_obligations'] = verify_selection(augmented, [case_id])
        row['expected_oracles'] = sorted({c for o in bundle['obligations']
            if o['obligation_id'] in row['coverage_obligations'] for c in o['required_checks']})
        records.append(row)
    return records


def audit_gaps(root=HISTORICAL):
    root = Path(root)
    summary = json.loads((root / 'workflow_summary.json').read_text())
    rows = json.loads((root / 'gpu_results.json').read_text())
    gaps = summary['coverage']['SELECTED_THREEWAY']['gaps']
    output = []
    for rv in (1, 2):
        target = f'SELECTED_THREEWAY-bg-2__rv-{rv}__count-1'
        if target not in gaps:
            raise ValueError('Historical gap snapshot changed')
        prior = [r for r in rows if r['case_id'] == f'GENERATED-GOLD-QPSK-RV{rv}']
        for row in prior:
            evidence = (ROOT / row['evidence_id']).resolve()
            if not evidence.is_relative_to((ROOT / 'reports/ldpc_v1').resolve()):
                raise ValueError('Evidence path out of scope')
            if hashlib.sha256(evidence.read_bytes()).hexdigest() != row['evidence_sha256']:
                raise ValueError('Evidence digest mismatch')
            if json.loads(evidence.read_text()) != row['result']:
                raise ValueError('Evidence record mismatch')
        output.append({'obligation_id': target, 'rv': rv,
            'historical_state': 'EXERCISED_UNQUALIFIED' if prior else 'NOT_EXERCISED',
            'historical_status': prior[0]['qualification']['status'] if prior else None,
            'classification': 'FEASIBLE_UNVERIFIED', 'execution_state': 'BLOCKED_BY_BUDGET',
            'proposed_candidate': f'LDPC-CLOSURE-MCS0-RV{rv}',
            'reason': 'A complete input passes the existing schema and independent geometry checks; GPU outcome remains unmeasured.'})
    return {'source_run': root.name, 'old_denominator': 25, 'new_denominator': 25,
            'model_revision': 'ldpc-v1 unchanged; candidate pool ldpc-v1.1', 'targets': output}


def inspect_rv_arrays(row, path):
    case = validate_case(row['result']['test_parameters'])
    if row['case_id'] != case.case_id or digest(case.model_dump(mode='json')) != row['input_sha256']:
        raise ValueError('Input binding mismatch')
    actual = row['result']['actual_result']
    geo = geometry(case.tb_size, case.code_rate)
    with np.load(path, allow_pickle=False) as data:
        payload, encoded, matched, received = (data[k] for k in ('payload_bytes', 'encoded', 'matched', 'received_bytes'))
        if any(hash_array(value) != actual[field] for value, field in
               ((payload, 'payload_sha256'), (encoded, 'encoded_sha256'), (matched, 'matched_sha256'), (received, 'received_sha256'))):
            raise ValueError('Saved array does not match original observation hash')
        indices = matched_indices(geo, case.g, case.mod_order, case.rv)
        reference = matched_reference(encoded, indices)
        if not np.array_equal(reference, matched):
            raise ValueError('Independent rate-matching mismatch')
        errors = int(np.unpackbits(payload ^ received, bitorder='big').sum())
        if errors != actual['bit_errors']:
            raise ValueError('Payload error count mismatch')
        index = indices[0]
        return {'classification': 'INCONCLUSIVE', 'A_bits': case.tb_size, 'G_bits': case.g,
                'bg': geo.bg, 'C': geo.count, 'Zc': geo.z, 'K_bits': geo.k,
                'K_prime_bits': geo.k_prime, 'filler_bits': geo.filler,
                'Ncb_bits': geo.n, 'rv': case.rv, 'k0': 13 * geo.z if case.rv == 1 else None,
                'E_bits': len(index), 'Qm': case.mod_order, 'unique_positions': int(np.unique(index).size),
                'systematic_positions_selected': int(np.count_nonzero(index < geo.k_prime - 2 * geo.z)),
                'payload_errors': errors, 'tb_crc': actual['tb_crc'],
                'rate_matching_reference': 'PASS', 'payload_sha256': actual['payload_sha256'],
                'encoded_sha256': actual['encoded_sha256'], 'matched_sha256': actual['matched_sha256'],
                'npz_sha256_observed_now': hashlib.sha256(Path(path).read_bytes()).hexdigest(),
                'npz_original_file_digest': 'NOT_RECORDED', 'llr_hash': 'NOT_RECORDED',
                'decoder_iterations': 10, 'decoder_input_dtype': 'float16',
                'scrambling': 'DISABLED', 'soft_combining': 'NOT_ESTABLISHED',
                'qualification': 'Array-level hashes bind selected arrays to recorded evidence; archive-level NPZ hash was not recorded.'}
