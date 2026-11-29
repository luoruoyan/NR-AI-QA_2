"""Host tests use illustrative records and never claim GPU coverage."""
from nr_ai_qa.ldpc.qualification import qualify
from nr_ai_qa.qa.runner import load_profiles, validate_case


def test_status_pass_alone_cannot_qualify():
    case = validate_case(load_profiles()['GOLD-QPSK']).model_dump(mode='json')
    obligation = {'obligation_id': 'RULE-X', 'required_checks': ['native_geometry']}
    for result in [{'case_id': 'wrong', 'status': 'PASS'},
                   {'case_id': case['case_id'], 'status': 'PASS',
                    'actual_result': {'checks': {'native_geometry': True}}}]:
        assert qualify(case, result, [obligation])['qualified_obligations'] == []


def test_invalid_input_does_not_qualify():
    assert qualify({'case_id': 'invalid'}, {}, [])['status'] == 'EVIDENCE_INVALID'


def test_nonzero_rv_recovery_failure_is_inconclusive_without_standalone_contract():
    from nr_ai_qa.qa.coverage_registry import IMAGE_DIGEST
    from nr_ai_qa.qa.runner import PINNED_COMMIT
    raw = load_profiles()['GOLD-QPSK'] | {'case_id': 'RV1-OBSERVATION', 'rv': 1, 'test_type': 'rv'}
    case = validate_case(raw).model_dump(mode='json')
    checks = {'native_geometry': True, 'crc_and_segmentation': True, 'rate_matching_bits': True,
              'payload_recovered': False, 'tb_crc_pass': False}
    result = {'case_id': case['case_id'], 'test_parameters': case, 'status': 'POTENTIAL_SDK_DEFECT',
              'SDK_commit': PINNED_COMMIT, 'GPU': 'NVIDIA H20', 'CUDA_version': '13.3',
              'actual_result': {'gpu_execution_started': True, 'payload_sha256': '1'*64, 'encoded_sha256': '2'*64,
                                'checks': checks, 'environment': {'commit': PINNED_COMMIT,
                                'compute_capability': '9.0', 'image_digest': IMAGE_DIGEST}}}
    q = qualify(case, result, [{'obligation_id': 'PAYLOAD', 'required_checks': ['payload_recovered']}])
    assert q['status'] == 'INCONCLUSIVE'
    assert q['qualified_obligations'] == []


import pytest


@pytest.mark.parametrize('fault,parent', [
    ('tb_crc_bit_flip', 'GOLD-QPSK'), ('cb_crc_bit_flip', 'SEG-BG2-TWO'),
    ('rv_mismatch', 'GOLD-QPSK'), ('llr_sign', 'GOLD-QPSK'),
    ('llr_zero', 'GOLD-QPSK'), ('filler_corruption', 'GOLD-QPSK'),
    ('cb_reorder', 'SEG-BG2-TWO'),
])
def test_registered_fault_requires_valid_profile(fault, parent):
    raw = load_profiles()[parent] | {'test_type': 'fault', 'expected_behavior': 'detect', 'fault': fault}
    assert validate_case(raw).fault == fault


@pytest.mark.parametrize('fault,parent', [('cb_crc_bit_flip','GOLD-QPSK'), ('cb_reorder','GOLD-QPSK'),
                                          ('tb_crc_bit_flip','SEG-BG2-TWO')])
def test_fault_rejects_wrong_code_block_geometry(fault, parent):
    raw = load_profiles()[parent] | {'test_type': 'fault', 'expected_behavior': 'detect', 'fault': fault}
    with pytest.raises(ValueError):
        validate_case(raw)


def test_scrambling_mismatch_requires_valid_profile():
    raw = load_profiles()['GOLD-QPSK'] | {'test_type': 'fault', 'expected_behavior': 'detect', 'fault': 'scrambling_mismatch'}
    assert validate_case(raw).fault == 'scrambling_mismatch'


def test_llr_detector_requires_actual_array_difference(tmp_path):
    import numpy as np
    from nr_ai_qa.ldpc.qualification import verify_fault_arrays
    case = validate_case(load_profiles()['GOLD-QPSK'] | {'test_type': 'fault', 'expected_behavior': 'detect', 'fault': 'llr_sign'}).model_dump(mode='json')
    raw = tmp_path / 'evidence.npz'
    payload = np.array([1, 2], dtype=np.uint8)
    signal = np.array([0, 1], dtype=np.uint8)
    clean = np.array([-2., 3.], dtype=np.float32)
    np.savez(raw, payload_bytes=payload, clean_payload=payload, matched_before_fault=signal,
             clean_matched=signal, clean_llr=clean, injected_llr=-clean)
    result = {'actual_result': {'fault': {'first_difference': {'count': 2}, 'location': 'demapper_output'}}}
    assert verify_fault_arrays(case, result, raw)
    np.savez(raw, payload_bytes=payload, clean_payload=payload, matched_before_fault=signal,
             clean_matched=signal, clean_llr=clean, injected_llr=clean)
    assert not verify_fault_arrays(case, result, raw)
