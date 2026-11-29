"""Qualify individual LDPC observations without interpreting model suggestions as evidence."""
from nr_ai_qa.qa.coverage_registry import evidence_is_gpu
from nr_ai_qa.qa.runner import validate_case


def qualify(case_dict, result_dict, obligations):
    failures = []
    try:
        case = validate_case(case_dict).model_dump(mode='json')
    except ValueError:
        return {'status': 'EVIDENCE_INVALID', 'qualified_obligations': [], 'failed_checks': ['INPUT_INVALID'], 'fault': None}
    actual = result_dict.get('actual_result') or {}
    checks = actual.get('checks') or {}
    if result_dict.get('case_id') != case['case_id'] or result_dict.get('test_parameters') != case:
        failures.append('INPUT_BINDING')
    if not evidence_is_gpu(result_dict):
        failures.append('GPU_PROVENANCE')
    if not actual.get('payload_sha256') or not actual.get('encoded_sha256'):
        failures.append('OBSERVATION_MISSING')
    status = result_dict.get('status')
    fault = None
    if case['test_type'] == 'fault':
        observation = actual.get('fault') or {}
        clean = actual.get('clean_control_checks') or {}
        difference = observation.get('first_difference') or {}
        supported_new = case['fault'] in {'tb_crc_bit_flip', 'cb_crc_bit_flip', 'rv_mismatch',
                                          'llr_sign', 'llr_zero', 'filler_corruption', 'cb_reorder', 'scrambling_mismatch'}
        difference_valid = (difference.get('count', 0) > 0 and observation.get('detector_result') is True
                            and observation.get('same_payload') is True and observation.get('clean_valid') is True
                            if supported_new else difference.get('count') == 1)
        detected = bool(status == 'EXPECTED_DETECTION' and clean and all(clean.values())
                        and difference_valid and observation.get('location')
                        and observation.get('seed') == case['seed'])
        fault = {'injection': case['fault'], 'observed': observation, 'clean_checks': clean,
                 'detected': detected, 'classification': 'CONTROLLED_INJECTION'}
        checks = dict(checks, paired_fault_detection=detected)
    elif status == 'EXPECTED_DETECTION':
        failures.append('UNEXPECTED_DETECTION_STATUS')
    qualified = []
    for obligation in obligations:
        required = obligation['required_checks']
        if not failures and status in {'PASS', 'EXPECTED_DETECTION'} and all(checks.get(name) is True for name in required):
            qualified.append(obligation['obligation_id'])
    known_bg = (case['case_id'] == 'BG-R067' and status == 'POTENTIAL_SDK_DEFECT'
                and actual.get('native_bg') == 2 and actual.get('sdk_helper_bg') == 1
                and checks.get('native_geometry') is True)
    failed = {name for name, passed in checks.items() if passed is False}
    standalone_rv = (case['test_type'] == 'rv' and case['rv'] != 0 and
                     status == 'POTENTIAL_SDK_DEFECT' and failed and
                     failed <= {'payload_recovered', 'tb_crc_pass', 'cb_crc_pass'} and
                     checks.get('rate_matching_bits') is True and checks.get('native_geometry') is True)
    verdict = ('EVIDENCE_INVALID' if failures else 'KNOWN_COMPONENT_DISCREPANCY' if known_bg else
               'INCONCLUSIVE' if status == 'INCONCLUSIVE' or standalone_rv else
               status if status in {'PASS', 'EXPECTED_DETECTION'} else 'VERIFIED_FAIL')
    return {'status': verdict, 'qualified_obligations': sorted(qualified),
            'failed_checks': failures, 'fault': fault,
            'classification_reason': 'NONZERO_RV_STANDALONE_RECOVERY_NOT_GUARANTEED' if standalone_rv else None}


def verify_fault_arrays(case, result, path):
    """Independently re-read the saved paired observations before accepting detection."""
    import numpy as np
    from nr_ai_qa.qa.oracle import geometry

    try:
        fault = case['fault']
        observation = result['actual_result']['fault']
        with np.load(path, allow_pickle=False) as data:
            if not np.array_equal(data['payload_bytes'], data['clean_payload']):
                return False
            if fault != 'filler_corruption' and not np.array_equal(data['matched_before_fault'], data['clean_matched']):
                return False
            if fault == 'rm_bit_flip':
                before, after = data['matched_before_fault'], data['matched']
            elif fault == 'pre_crc_bit_flip':
                before = np.unpackbits(data['payload_bytes'], bitorder='big')
                after = np.unpackbits(data['received_bytes'], bitorder='big')
            elif fault == 'filler_corruption':
                before, after = data['clean_blocks'], data['segmented']
                geo = geometry(case['tb_size'], case['code_rate'])
                if not geo.k_prime <= observation['offset'] < geo.k:
                    return False
            elif fault in {'llr_sign', 'llr_zero'}:
                before, after = data['clean_llr'], data['injected_llr']
                expected = -before if fault == 'llr_sign' else np.zeros_like(before)
                if not np.array_equal(after, expected):
                    return False
            elif fault in {'rv_mismatch', 'scrambling_mismatch'}:
                before, after = data['clean_derated'], data['injected_derated']
            else:
                before, after = data['clean_checker_input'], data['injected_checker_input']
                if fault == 'cb_reorder' and not np.array_equal(after, before[:, ::-1]):
                    return False
                if fault in {'tb_crc_bit_flip', 'cb_crc_bit_flip'}:
                    index = case['tb_size'] if fault == 'tb_crc_bit_flip' else geometry(case['tb_size'], case['code_rate']).k_prime - 1
                    if observation['offset'] != index or before[index, 0] == after[index, 0]:
                        return False
            if before.shape != after.shape:
                return False
            count = int(np.count_nonzero(before != after))
            return count > 0 and count == observation['first_difference']['count']
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return False
