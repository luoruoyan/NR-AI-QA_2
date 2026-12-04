"""Project new scoped observations into the existing offline dashboard snapshot."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/final_completion'
SNAPSHOT = ROOT / 'data/replay/final_release/snapshot.json'


def write_snapshot(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    (path.parent / 'snapshot.sha256').write_text(digest + '\n')
    return digest


def merge_diagnostics(data, summary):
    final = data['final_investigation']
    by_index = {x['index']: x for x in summary['samples']}
    for row in final['noise_reversals']:
        if row['index'] in by_index:
            x = by_index[row['index']]
            row.update({'current_reverse_errors': x['reverse_errors'],
                        'current_isolated_clean_errors': x['isolated_clean_errors'],
                        'current_isolated_biased_errors': x['isolated_biased_errors'],
                        'current_scaled_llr_replay_errors': x['llr_replay_scaled_errors'],
                        'current_diagnostic_scope': summary['qualification']})
    data['investigations']['noise']['statistical']['current_diagnostics'] = summary
    final['completion_diagnostics'] = summary
    return data


def merge_feedback_and_gate(data, feedback, gate):
    if feedback.get('feedback_cycle') != 'COMPLETE_IN_SCOPE':
        raise ValueError('Feedback cycle is not validated')
    if gate.get('kind') != 'SCOPED_ENGINE_DECISION_NOT_FULL_REGRESSION_WORKFLOW':
        raise ValueError('Unexpected gate scope')
    data['final_investigation']['live_feedback_cycle'] = feedback
    data['sources']['scoped_demonstration_gate'] = gate
    for row in data['regression']['pusch_runs']:
        if row.get('run_id') == gate['run_id']:
            row['scoped_current_gate'] = gate['verdicts']['current'] + ' (仅 3 个 PUSCH 案例)'
            row['scoped_differential'] = gate['verdicts']['differential']
            row['scoped_change_qualification'] = gate['verdicts']['change_qualification']
    return data


def main():
    data = json.loads(SNAPSHOT.read_text())
    order = json.loads((OUT / 'pusch_noise_order_controls.json').read_text())
    process = json.loads((OUT / 'pusch_noise_process_controls.json').read_text())
    replay = json.loads((OUT / 'pusch_noise_llr_replay.json').read_text())
    llr = json.loads((OUT / 'pusch_noise_llr_analysis.json').read_text())
    samples = []
    for index in (22, 24, 42):
        reverse, = [x for x in order['records'] if x['index'] == index]
        clean, = [x for x in process['records'] if x['index'] == index and x['mode'] == 'clean_only']
        biased, = [x for x in process['records'] if x['index'] == index and x['mode'] == 'biased_only']
        scaled, = [x for x in replay['records'] if x['index'] == index and x['mode'] == 'scaled_clean']
        numeric, = [x for x in llr['records'] if x['index'] == index]
        samples.append({'index': index, 'reverse_errors': [x['measurement']['bit_errors'] for x in reverse['observations']],
                        'isolated_clean_errors': clean['observations'][0]['measurement']['bit_errors'],
                        'isolated_biased_errors': biased['observations'][0]['measurement']['bit_errors'],
                        'llr_replay_scaled_errors': scaled['payload_bit_errors'],
                        'llr_sign_flips': numeric['sign_flips'], 'llr_max_scaling_residual': numeric['max_abs_residual']})
    summary = {'run_id': order['run_id'], 'llr_replay_run_id': replay['run_id'],
               'qualification': 'SCOPED_ARRAYS_RECHECKED_CORE_RUNTIME_NOT_ASSESSED',
               'historical_payload_identity': 'NOT_INDEPENDENTLY_VERIFIABLE',
               'population_inference': 'NOT_VALID_FOR_SELECTED_SAMPLES', 'samples': samples}
    merge_diagnostics(data, summary)
    # Preserve the sanitized per-job observations, not the private IQ/LLR arrays.
    data['final_investigation']['noise_timeline_evidence'] = {
        'order': order, 'process': process, 'llr_replay': replay,
        'public_reports': ['docs/final_completion/pusch_noise_order_controls.json',
                           'docs/final_completion/pusch_noise_process_controls.json',
                           'docs/final_completion/pusch_noise_llr_replay.json'],
        'private_raw_scope': 'SERVER_ONLY_NOT_INCLUDED_IN_PUBLIC_REPLAY'}
    public_noise = ROOT / 'evidence/investigations/pusch_noise'
    plan_files = ('controlled_fault_plan.json', 'reproduction_plan.json',
                  'order_and_process_plan.json', 'llr_replay_plan.json')
    plans = [json.loads((public_noise / name).read_text()) for name in plan_files
             if (public_noise / name).is_file()]
    data['final_investigation']['noise_timeline_evidence']['plans'] = {p['run_id']: p for p in plans}
    data['final_investigation']['feedback_revisions'] = [
        json.loads((OUT / filename).read_text()) for filename in
        ('live_pusch_feedback.json', 'live_pusch_feedback_repair.json', 'live_feedback_closed_loop.json')
        if (OUT / filename).exists()]
    live_call = OUT / 'live_feedback_closed_loop_v2.json'
    if live_call.exists():
        data['final_investigation']['live_feedback_call'] = json.loads(live_call.read_text())
    data['final_investigation']['followup'] = json.loads((OUT / 'ai_followup_ledger.json').read_text())
    data['final_investigation']['completion_regression_inventory'] = json.loads((OUT / 'full_regression_qualification.json').read_text())
    data['final_investigation']['completion_bg_boundary'] = json.loads((OUT / 'bg_boundary_qualification.json').read_text())
    gates_path = OUT / 'formal_quality_gates.json'
    if gates_path.exists():
        data['sources']['completion_formal_workflow'] = json.loads(gates_path.read_text())
    targeted_path = OUT / 'targeted_pusch_qualification.json'
    if targeted_path.exists():
        targeted = json.loads(targeted_path.read_text())
        data['final_investigation']['completion_targeted_pusch'] = targeted
        runs = data['regression']['pusch_runs']
        runs[:] = [x for x in runs if x.get('run_id') != targeted['run_id']]
        runs.append({'run_id': targeted['run_id'], 'scenario': 'PUSCH targeted qualification',
                     'status': targeted['core_runtime_status'],
                     'actual_gpu_cases': len(targeted['cases']),
                     'case_evidence_qualification': 'QUALIFIED_CASES_IN_THIS_RUN_ONLY',
                     'source_sha256': targeted['source_sha256'], 'plan_sha256': targeted['plan_sha256'],
                     'qualified_case_ids': ', '.join(x['case_id'] for x in targeted['cases'])})
    for row in data['regression'].get('pusch_runs', []):
        if row.get('run_id') == 'final-regression-20261203-r1':
            row['node_audit'] = '66 passed; 22 host-only, 44 GPU-related; case evidence incomplete'
            row['formal_workflow_admission'] = 'PLAN_BLOCKED: IMPACT_REVIEW_REQUIRED'
    feedback_path = OUT / 'live_feedback_closeout.json'
    scoped_gate_path = OUT / 'scoped_demonstration_gate.json'
    if feedback_path.exists() and scoped_gate_path.exists():
        merge_feedback_and_gate(data, json.loads(feedback_path.read_text()), json.loads(scoped_gate_path.read_text()))
    # An updated presentation module changes the project-wide source manifest.
    # Preserve the historical GPU binding; do not elevate old evidence.
    try:
        from nr_ai_qa.ldpc.cli import source_manifest
        from nr_ai_qa.regression.provenance import digest as source_digest
        current = source_digest(source_manifest())
        data['sources']['current_project_source_sha256'] = current
        data['sources']['dashboard_change_qualification'] = 'GPU_REQUALIFICATION_REQUIRED'
    except (ImportError, OSError, ValueError):
        data['sources']['dashboard_change_qualification'] = 'CURRENT_SOURCE_MANIFEST_NOT_AVAILABLE'
    digest = write_snapshot(SNAPSHOT, data)
    print(json.dumps({'snapshot_sha256': digest, 'diagnostic_samples': len(samples)}))


if __name__ == '__main__': main()
