import json
from pathlib import Path

from nr_ai_qa.dashboard.investigation_views import ai_followup_groups, bg_scan_rows, noise_events

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT / 'data/replay/final_release/snapshot.json'


def snapshot():
    return json.loads(SNAPSHOT.read_text())


def test_live_followup_keeps_validation_blocking_and_actual_execution_distinct():
    groups = ai_followup_groups(snapshot(), 'BOTH')
    assert any(x['call_id'] for x in groups['validation'])
    assert any(x['status'] == 'EXPERIMENT_BLOCKED' for x in groups['blocked'])
    assert any(x['run_id'] == 'noise-live-redesign-20261203-r1' for x in groups['executed'])
    assert all(x.get('mode') == 'LIVE' for x in groups['validation'])
    assert not any(x.get('run_id') for x in groups['blocked'])


def test_bg_points_are_actual_configurations_with_bound_evidence():
    rows, evidence = bg_scan_rows(snapshot())
    assert len(rows) == 9
    assert all({'A', 'R', 'seed', 'python_bg', 'native_N'} <= set(r) for r in rows)
    assert evidence['run_id'] == 'bg-component-controls-20261203-r1'
    assert len(evidence['arrays_sha256']) == 64
    assert evidence['core_runtime_qualification'] == 'NOT_ASSESSED'


def test_noise_timeline_preserves_distinct_runs_and_real_measurements():
    events = noise_events(snapshot())
    assert [e['run_id'] for e in events] == ['v23-20261127', 'noise-live-redesign-20261203-r1', 'pusch-reversal-controls-20261203-r2', 'pusch-order-process-20261204-r1', 'pusch-llr-replay-20261204-r2']
    assert events[0]['time_precision'] == 'RUN_ID_DATE_ONLY'
    assert len(events[3]['records']) == 9
    assert len(events[4]['records']) == 9
    assert all('array_sha256' in r for r in events[4]['records'])
    assert events[4]['core_runtime_qualification'] == 'NOT_ASSESSED'


def test_executed_bg_alternative_does_not_claim_original_proposal_executed():
    groups = ai_followup_groups(snapshot(), 'LDPC')
    bg = next(x for x in groups['executed'] if x['run_id'] == 'bg-component-controls-20261203-r1')
    assert bg['core_runtime_qualification'] == 'NOT_ASSESSED'
    assert '替代' in bg['relationship']
    assert not any(x.get('scenario') == 'PUSCH' for x in groups['validation'])


def test_historical_pusch_live_candidate_is_not_hidden_or_upgraded():
    rows = ai_followup_groups(snapshot(), 'PUSCH')['executed']
    historic = next(x for x in rows if x['case_id'] == 'V22-M0-P273-D41-R1')
    assert historic['run_id'] == 'v22-20261127'
    assert historic['core_runtime_qualification'] == 'HISTORICAL_SCOPED_RESULT'
    assert '不证明' in historic['relationship']


def test_noise_experiment_plan_exposes_actual_case_configuration():
    plans = snapshot()['final_investigation']['noise_timeline_evidence']['plans']
    order_plan = plans['pusch-order-process-20261204-r1']
    sample = next(row for row in order_plan['samples'] if row['index'] == 22)
    assert sample['case']['mcs'] == 4
    assert sample['case']['num_prbs'] == 32
    assert sample['case']['snr_db'] == -3.5
    assert order_plan['plan_sha256']
