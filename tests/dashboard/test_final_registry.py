import copy
import pytest
from nr_ai_qa.dashboard.final_registry import load_registry, validate_registry, unique_cases, workflow_html


def test_registry_is_single_integrity_checked_offline_source():
    data = load_registry()
    assert data['kind'] == 'SANITIZED_OFFLINE_EVIDENCE'
    assert set(data['scenarios']) == {'PUSCH', 'LDPC'}
    assert data['scenarios']['PUSCH']['qualification_scope'] == 'FROZEN_RUN_SOURCE_SCOPED_RESULT'
    assert data['scenarios']['LDPC']['qualification_scope'] == 'CURRENT_SOURCE_SCOPED_RESULT'
    assert data['scenarios']['LDPC']['current_source_qualification'] == 'GPU_REQUALIFICATION_REQUIRED'
    assert data['scenarios']['LDPC']['coverage']['SELECTED_THREEWAY']['qualified'] == 25


def test_rv_selection_counts_and_filler_are_derived_from_the_recorded_geometry():
    from nr_ai_qa.dashboard.final_registry import rv_selection_summary
    result = rv_selection_summary({'tb_size':288, 'code_rate':0.3701171875, 'rv':1},
        {'geometry':{'bg':2, 'z':40, 'count':1, 'k':400, 'k_prime':304, 'n':2000},
         'G':768, 'Qm':2, 'k0':520}, {'checks':{'rate_matching_bits':True}})
    assert result['systematic_unique'] == 0
    assert result['parity_unique'] == 768
    assert result['repeated_selections'] == 0
    assert result['filler_positions_skipped'] == 96
    assert result['initial_punctured_positions'] == 80
    assert result['unselected_valid_buffer_positions'] == 1136
    assert result['harq_status'] == 'HARQ_COMBINING_NOT_VERIFIED'


def test_rv_selection_rejects_unverified_or_mismatched_geometry():
    from nr_ai_qa.dashboard.final_registry import rv_selection_summary
    with pytest.raises(ValueError):
        rv_selection_summary({'tb_size':288, 'code_rate':0.3701171875, 'rv':1},
            {'geometry':{'bg':1, 'z':40, 'count':1, 'k':400, 'k_prime':304, 'n':2000},
             'G':768, 'Qm':2, 'k0':520}, {'checks':{'rate_matching_bits':True}})


def test_ldpc_pair_matrix_only_uses_declared_obligations_and_evidence():
    from nr_ai_qa.dashboard.final_registry import combination_rows
    obligations = [
        {'obligation_id':'PAIRWISE-bg-2__rv-1','category':'PAIRWISE','evidence_ids':['e1']},
        {'obligation_id':'PAIRWISE-bg-2__rv-2','category':'PAIRWISE','evidence_ids':[]},
        {'obligation_id':'PAIRWISE-rv-0__qm-2','category':'PAIRWISE','evidence_ids':['e2']},
    ]
    rows = combination_rows(obligations, 'PAIRWISE', ('bg','rv'))
    assert [(r['bg'], r['rv'], r['status']) for r in rows] == [
        ('2','1','EVIDENCE_QUALIFIED'), ('2','2','NOT_QUALIFIED')]
    assert rows[0]['evidence_ids'] == ['e1']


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
    bg_cases = {x['case_id']:x for x in data['investigations']['bg']['cases']}
    assert bg_cases['BG-R067']['status'] == 'KNOWN_COMPONENT_DISCREPANCY'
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
    assert data['scenarios']['PUSCH']['qualified_gpu_cases'] == 51
    assert data['scenarios']['PUSCH']['qualified_cases'] == 53
    assert len(data['scenarios']['PUSCH']['host_validation_cases']) == 2
    assert data['scenarios']['PUSCH']['historical_qualified_gpu_cases'] == 15
    assert data['scenarios']['LDPC']['qualified_gpu_cases'] == 31


def test_default_cases_have_verifiable_evidence_hashes():
    data = load_registry()
    for scenario in data['scenarios'].values():
        assert all(len(row.get('evidence_sha256', '')) == 64 for row in scenario['cases'])


def test_current_ldpc_coverage_is_separate_from_historical_model_result():
    data = load_registry()
    ldpc = data['scenarios']['LDPC']
    assert len(ldpc['run_ids']) == 2
    assert ldpc['coverage']['SELECTED_THREEWAY'] == {'qualified': 25, 'target': 25}
    assert ldpc['historical_coverage']['SELECTED_THREEWAY'] == {'qualified': 25, 'target': 25}
    assert all(c['source_sha256'] == data['sources']['gpu_execution_source_sha256'] for c in ldpc['cases'])
    assert data['scenarios']['PUSCH']['coverage']['RULE'] == {'target':13,'qualified':13}
    assert data['scenarios']['PUSCH']['coverage']['PARAMETER'] == {'target':19,'qualified':19}
    assert data['scenarios']['PUSCH']['coverage']['PAIRWISE'] == {'target':60,'qualified':60}
    assert data['scenarios']['PUSCH']['coverage']['THREE_WAY'] == {'target':18,'qualified':18}
    assert data['scenarios']['PUSCH']['coverage']['FAULT_DETECTION'] == {'target':4,'qualified':4}
    assert data['scenarios']['PUSCH']['historical_coverage']['PAIRWISE'] == {'qualified': 60, 'target': 60}
    assert data['scenarios']['LDPC']['coverage']['PAIRWISE'] == {'qualified': 27, 'target': 27}
    assert all(x['evidence_status'] == 'QUALIFIED_RECORD' for x in data['scenarios']['PUSCH']['cases'])
    advice = data['ai']['pusch_advice']
    assert advice and advice[0]['validation'] == 'ACCEPTED'
    assert advice[0]['gpu_executed'] and advice[0]['evidence_qualified']


def test_dashboard_distinguishes_current_project_source_from_frozen_gpu_source():
    from nr_ai_qa.dashboard.app import project_scope
    data=load_registry()
    assert data['sources']['current_project_source_sha256'] != data['sources']['gpu_execution_source_sha256']
    assert data['scenarios']['PUSCH']['current_source_qualification'] == 'GPU_REQUALIFICATION_REQUIRED'
    scoped=project_scope(data,'Current Qualified')
    assert scoped['scenarios']['PUSCH']['cases']
    assert scoped['scenarios']['PUSCH']['coverage']['FAULT_DETECTION'] == {'target':4,'qualified':4}
    assert len(scoped['scenarios']['PUSCH']['host_validation_cases']) == 2
    assert all(row['source_sha256']==data['sources']['gpu_execution_source_sha256']
               for row in scoped['scenarios']['PUSCH']['cases'])


def test_pusch_pair_and_threeway_predicates_preserve_the_declared_values():
    from nr_ai_qa.dashboard.scientific_models import predicate_combination_rows
    obligations=load_registry()['scenarios']['PUSCH']['obligations']
    pair=predicate_combination_rows(obligations, 'PAIRWISE', ('mcs','num_prbs'))
    triple=predicate_combination_rows(obligations, 'THREE_WAY', ('mcs','num_prbs','dmrs_id'))
    assert any(x['obligation_id']=='PAIR-mcs-0__num_prbs-1' and x['mcs']=='0' and x['num_prbs']=='1' and x['evidence_ids'] for x in pair)
    assert triple and all(x['evidence_ids'] for x in triple)


def test_reversal_results_preserve_historical_and_current_observations():
    data=load_registry()['final_investigation']
    rows={x['index']:x for x in data['noise_reversals']}
    assert set(rows)=={22,24,42}
    assert all(x['historical_iq_match'] and x['reproduced_biased_errors']==0 for x in rows.values())
    assert rows[22]['clean_bit_errors']==4
    assert rows[22]['reproduced_clean_errors']==3
    assert rows[22]['clean_repeat_errors']==1
    assert data['reversal_reproduction']['core_runtime_qualification']=='NOT_ASSESSED'
