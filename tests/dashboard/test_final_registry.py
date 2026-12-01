import copy
import pytest
from nr_ai_qa.dashboard.final_registry import load_registry, validate_registry, unique_cases, workflow_html


def test_registry_is_single_integrity_checked_offline_source():
    data = load_registry()
    assert data['kind'] == 'SANITIZED_OFFLINE_EVIDENCE'
    assert set(data['scenarios']) == {'PUSCH', 'LDPC'}
    assert data['scenarios']['PUSCH']['qualification_scope'] == 'HISTORICAL_SCOPED_RESULT'
    assert data['scenarios']['LDPC']['qualification_scope'] == 'RECORDED_SOURCE_ONLY'
    assert data['scenarios']['LDPC']['current_source_qualification'] == 'REQUALIFICATION_REQUIRED'
    assert data['scenarios']['LDPC']['coverage']['SELECTED_THREEWAY']['qualified'] == 25


def test_registry_rejects_impossible_coverage_and_unknown_case_status():
    data = load_registry()
    bad = copy.deepcopy(data)
    bad['scenarios']['LDPC']['coverage']['RULE']['qualified'] = 7
    with pytest.raises(ValueError):
        validate_registry(bad)
    bad = copy.deepcopy(data)
    bad['regression']['quality_gates']['current_run'] = 'UNKNOWN_PASS'
    with pytest.raises(ValueError):
        validate_registry(bad)
    bad = copy.deepcopy(data)
    bad['scenarios']['LDPC']['cases'][0]['status'] = 'UNKNOWN_PASS'
    with pytest.raises(ValueError):
        validate_registry(bad)


def test_unique_case_count_does_not_count_same_case_twice():
    rows = [{'run_id': 'A', 'case_id': 'C'}, {'run_id': 'A', 'case_id': 'C'},
            {'run_id': 'B', 'case_id': 'C'}]
    assert unique_cases(rows) == 1


def test_animation_controls_and_accessibility_are_present():
    html = workflow_html([{'label': 'Oracle', 'state': 'VERIFIED'},
                          {'label': 'Execution', 'state': 'NOT_EXECUTED'}])
    for label in ('Play', 'Pause', 'Reset', 'Step', 'Speed', 'prefers-reduced-motion'):
        assert label in html
    assert 'NOT_EXECUTED' in html and 'VERIFIED' in html
    assert 'matchMedia' in html
    assert 'fetch(' not in html and 'http://' not in html and 'https://' not in html


def test_missing_snapshot_never_defaults_to_pass(tmp_path):
    with pytest.raises(OSError):
        load_registry(tmp_path)


def test_recorded_findings_and_ai_rejections_are_not_pass():
    data = load_registry()
    cases = {x['case_id']: x for x in data['scenarios']['LDPC']['cases']}
    assert cases['GENERATED-GOLD-QPSK-RV1']['status'] == 'INCONCLUSIVE'
    assert cases['GENERATED-GOLD-QPSK-RV1']['bit_errors'] == 138
    assert cases['BG-R067']['status'] == 'KNOWN_COMPONENT_DISCREPANCY'
    assert data['regression']['ldpc']['pending'] == ['LDPC-BG-BOUNDARY']
    assert data['ai']['current_diagnostic']['status'] == 'REJECTED'
    assert data['ai']['current_diagnostic']['gpu_execution'] == 'NOT_EXECUTED_FOR_REJECTED_PROPOSALS'


def test_scenario_run_filter_does_not_mix_cases():
    from nr_ai_qa.dashboard.app import rows_for
    data = load_registry()
    record = data['scenarios']['LDPC']
    run = record['run_ids'][0]
    rows = rows_for(record, run)
    assert rows and all(row['run_id'] == run for row in rows)
    assert not rows_for(record, 'NOT_A_RUN')
    assert not rows_for(data['scenarios']['PUSCH'], run)


def test_pusch_history_and_ldpc_records_have_distinct_provenance():
    data = load_registry()
    assert data['scenarios']['PUSCH']['qualified_gpu_cases'] == 15
    assert data['scenarios']['LDPC']['qualified_gpu_cases'] == 34
    assert data['scenarios']['PUSCH']['coverage']['PAIRWISE'] == {'qualified': 60, 'target': 60}
    assert data['scenarios']['LDPC']['coverage']['PAIRWISE'] == {'qualified': 27, 'target': 27}
    assert all(x['qualification_scope'] == 'HISTORICAL_SCOPED_RESULT' for x in [data['scenarios']['PUSCH']])
    advice = data['ai']['pusch_advice']
    assert advice and advice[0]['validation'] == 'ACCEPTED'
    assert advice[0]['gpu_executed'] and advice[0]['evidence_qualified']
