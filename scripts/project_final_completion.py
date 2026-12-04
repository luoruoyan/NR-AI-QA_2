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
    digest = write_snapshot(SNAPSHOT, data)
    print(json.dumps({'snapshot_sha256': digest, 'diagnostic_samples': len(samples)}))


if __name__ == '__main__': main()
