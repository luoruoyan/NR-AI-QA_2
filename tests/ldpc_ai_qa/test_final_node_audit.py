import json
from pathlib import Path

from scripts.audit_final_regression import classify_node, inspect_node, planned_case_ids


def test_host_validation_is_not_counted_as_gpu():
    assert classify_node('tests/pusch/test_pusch_parameters.py::test_invalid_external_cases_do_not_initialize_gpu[update0-CONFIGURATION_ERROR]') == 'HOST_ONLY'
    assert classify_node('tests/ldpc/test_boundaries.py::test_clause_exact_boundaries[3824-0.67-2]') == 'HOST_ONLY'


def test_fault_and_statistical_nodes_keep_their_distinct_types():
    assert classify_node('tests/pusch/test_pusch_faults.py::test_p05_detects_repeated_output_change[X]') == 'CONTROLLED_FAULT'
    assert classify_node('tests/ldpc/test_awgn.py::test_awgn_statistics[LOW]') == 'GPU_STATISTICAL'
    assert classify_node('tests/ldpc/test_rate_matching.py::test_gpu_rate_matching_every_rv[1-2-X]') == 'GPU_COMPONENT'


def test_case_identity_is_extracted_only_from_supported_test_contract():
    assert planned_case_ids('tests/ldpc/test_rate_matching.py::test_gpu_rate_matching_every_rv[1-2-start_factors1]') == ['RV-BG2-1']
    assert planned_case_ids('tests/ldpc/test_awgn.py::test_awgn_reproducible_point') == ['AWGN-MID']
    assert planned_case_ids('tests/pusch/test_pusch_awgn.py::test_p03_gpu_awgn_statistics[P03-MID]') == ['P03-MID']
    assert planned_case_ids('tests/unknown.py::test_unknown[anything]') == []


def test_modified_evidence_cannot_be_qualified(tmp_path):
    log = tmp_path / 'a.log'; xml = tmp_path / 'a.xml'
    log.write_text('changed')
    xml.write_text('<testsuites><testsuite><testcase name="x"/></testsuite></testsuites>')
    row = {'node_id': 'tests/ldpc/test_golden_cases.py::test_golden_qpsk',
           'log_sha256': '0' * 64, 'junit_sha256': '0' * 64}
    out = inspect_node(row, log, xml)
    assert out['evidence_qualification'] == 'UNQUALIFIED'
    assert out['artifacts']['node_log'] == 'PRESENT_UNVERIFIED'
    assert out['artifacts']['case_raw_result'] == 'MISSING_UNRECOVERABLE'
