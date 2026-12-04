"""Publish narrowly scoped, sanitized projections of real investigation records.

This tool never exports IQ, LLR, SDK code, credentials, raw model prompts or logs.
Original file hashes bind each projection to the private/source record. It does
not change evidence qualification or calculate new test results.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'evidence' / 'investigations'

# Friendly names identify purpose; run IDs remain in original records.
SOURCES = {
    'ldpc_bg_boundary/experiment_plan.json': 'reports/final_investigation/bg-component-controls-20261203-r1/plan.json',
    'ldpc_bg_boundary/execution_record.json': 'reports/final_investigation/bg-component-controls-20261203-r1/execution.json',
    'ldpc_bg_boundary/scan_and_decoder_results.json': 'reports/final_investigation/bg-component-controls-20261203-r1/worker_result.json',
    'ldpc_bg_boundary/boundary_analysis.json': 'docs/final_completion/bg_boundary_qualification.json',
    'ldpc_bg_boundary/decoder_wrapper_analysis.json': 'docs/final_completion/bg_decoder_wrapper_qualification.json',
    'pusch_noise/historical_pair_statistics.json': 'docs/final_investigation/pusch_noise_statistics.json',
    'pusch_noise/controlled_fault_plan.json': 'reports/final_investigation/noise-live-redesign-20261203-r1/plan.json',
    'pusch_noise/controlled_fault_execution.json': 'reports/final_investigation/noise-live-redesign-20261203-r1/execution.json',
    'pusch_noise/controlled_fault_results.json': 'docs/final_investigation/live_gpu_noise_result.json',
    'pusch_noise/reproduction_plan.json': 'reports/final_investigation/pusch-reversal-controls-20261203-r2/plan.json',
    'pusch_noise/reproduction_execution.json': 'reports/final_investigation/pusch-reversal-controls-20261203-r2/execution.json',
    'pusch_noise/reproduction_results.json': 'reports/final_investigation/pusch-reversal-controls-20261203-r2/worker_result.json',
    'pusch_noise/order_and_process_plan.json': 'reports/final_investigation/pusch-order-process-20261204-r1/plan.json',
    'pusch_noise/order_control_results.json': 'docs/final_completion/pusch_noise_order_controls.json',
    'pusch_noise/process_control_results.json': 'docs/final_completion/pusch_noise_process_controls.json',
    'pusch_noise/llr_replay_plan.json': 'reports/final_investigation/pusch-llr-replay-20261204-r2/plan.json',
    'pusch_noise/llr_replay_results.json': 'docs/final_completion/pusch_noise_llr_replay.json',
    'pusch_noise/llr_numerical_analysis.json': 'docs/final_completion/pusch_noise_llr_analysis.json',
    'pusch_noise/hypothesis_assessments.json': 'docs/final_completion/pusch_noise_hypothesis_updates.json',
    'ai_followup/noise_initial_advice.json': 'docs/final_investigation/live_noise_advice.json',
    'ai_followup/noise_redesign.json': 'docs/final_investigation/live_noise_redesign.json',
    'ai_followup/noise_experiment_feedback.json': 'docs/final_investigation/live_noise_feedback.json',
    'ai_followup/noise_reproduction_feedback.json': 'docs/final_investigation/live_reversal_feedback.json',
    'ai_followup/bg_boundary_feedback.json': 'docs/final_investigation/live_bg_feedback.json',
    'ai_followup/feedback_format_rejection.json': 'docs/final_completion/live_pusch_feedback.json',
    'ai_followup/feedback_budget_rejection.json': 'docs/final_completion/live_pusch_feedback_repair.json',
    'ai_followup/feedback_fact_review.json': 'docs/final_completion/live_feedback_closed_loop.json',
    'ai_followup/validated_feedback.json': 'docs/final_completion/live_feedback_closed_loop_v2.json',
    'ai_followup/feedback_outcome.json': 'docs/final_completion/live_feedback_closeout.json',
    'ai_followup/followup_queue.json': 'docs/final_completion/ai_followup_ledger.json',
    'regression/node_inventory.json': 'docs/final_completion/full_regression_node_inventory.json',
    'regression/qualification_gaps.json': 'docs/final_completion/full_regression_gaps.json',
    'regression/regression_qualification.json': 'docs/final_completion/full_regression_qualification.json',
    'regression/formal_gate_status.json': 'docs/final_completion/formal_quality_gates.json',
    'regression/scoped_gate_result.json': 'docs/final_completion/scoped_demonstration_gate.json',
}


def redact(value):
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key.lower() in {'api_key', 'apikey', 'authorization_header', 'access_token', 'raw_prompt', 'raw_request'}:
                out[key] = '[REDACTED]'
            elif key.lower() in {'raw_response', 'raw_payload'}:
                out[key] = '[PRIVATE]'
            else:
                out[key] = redact(item)
        return out
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, str) and (value.startswith('/root/') or value.startswith('/home/')):
        return '[PRIVATE_SERVER_PATH]'
    return value


def export():
    records = []
    for destination, source in SOURCES.items():
        path = ROOT / source
        if not path.is_file():
            raise FileNotFoundError(source)
        raw = path.read_bytes()
        original = json.loads(raw)
        public = redact(original)
        output = OUT / destination
        output.parent.mkdir(parents=True, exist_ok=True)
        payload = (json.dumps(public, ensure_ascii=False, indent=2) + '\n').encode()
        output.write_bytes(payload)
        records.append({'artifact': destination, 'source': source,
                        'original_sha256': hashlib.sha256(raw).hexdigest(),
                        'public_sha256': hashlib.sha256(payload).hexdigest(),
                        'classification': 'SANITIZED_JSON_PROJECTION',
                        'redaction_applied': public != original})
    manifest = {'schema': 'nrqa-public-investigation-evidence',
                'scope': 'Recorded observations only; original hashes do not grant current-source qualification.',
                'private_assets': 'Original artifacts remain on server; reviewed arrays and sanitized logs/AI records are available in evidence/reproducibility. SDK binaries and complete HTTP requests are not included.',
                'artifacts': records}
    (OUT / 'evidence_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    return len(records)


if __name__ == '__main__':
    print(f'Exported {export()} evidence projections to {OUT.relative_to(ROOT)}')
