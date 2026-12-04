"""Independently recheck saved order/process arrays and project observations."""
import hashlib
import json
from pathlib import Path

import numpy as np
from nr_ai_qa.qa.runner import hash_array
from nr_ai_qa.regression.provenance import digest
from scripts.budgeted_gpu_pytest import canonical_plan_sha

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / 'reports/final_investigation/pusch-order-process-20261204-r1'
PRIOR = ROOT / 'reports/final_investigation/pusch-reversal-controls-20261203-r2'
OUT = ROOT / 'docs/final_completion'


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_observation(payload, received, crc, observation):
    if payload.shape != received.shape or payload.dtype != np.uint8 or received.dtype != np.uint8:
        raise ValueError('Payload shape/dtype mismatch')
    errors = int(np.unpackbits(payload ^ received).sum())
    if errors != observation['bit_errors'] or crc.tolist() != observation['crc']:
        raise ValueError('Saved payload/CRC differs from recorded observation')
    return errors


def compare_scaled_llrs(clean, biased, scale):
    if clean.shape != biased.shape or not np.isfinite(clean).all() or not np.isfinite(biased).all():
        raise ValueError('LLR shape or finite check failed')
    c = clean.astype(np.float32); b = biased.astype(np.float32); predicted = c * scale
    residual = b - predicted
    return {'scope': 'APPROXIMATE_EQUIVALENCE_ONLY', 'scale': scale,
            'clean_shape': list(clean.shape), 'clean_dtype': str(clean.dtype), 'biased_dtype': str(biased.dtype),
            'sign_flips': int(np.count_nonzero(np.signbit(c) != np.signbit(b))),
            'exact_equal': bool(np.array_equal(predicted, b)),
            'max_abs_residual': float(np.max(np.abs(residual))),
            'mean_abs_residual': float(np.mean(np.abs(residual))),
            'clean_mean_abs': float(np.mean(np.abs(c))), 'biased_mean_abs': float(np.mean(np.abs(b)))}


def main():
    plan = json.loads((RUN / 'plan.json').read_text())
    if plan['plan_sha256'] != canonical_plan_sha({k: v for k, v in plan.items() if k != 'plan_sha256'}):
        raise ValueError('Plan changed')
    before = json.loads((RUN / 'source_manifest_before.json').read_text())
    after = json.loads((RUN / 'source_manifest_after.json').read_text())
    if digest(before) != plan['source_sha256'] or digest(after) != plan['source_sha256']:
        raise ValueError('Source changed')
    prior = json.loads((PRIOR / 'worker_result.json').read_text())
    if sha(PRIOR / 'private_arrays.npz') != plan['prior_array_sha256']:
        raise ValueError('Prior raw array changed')
    journal = [json.loads(x) for x in (RUN / 'journal.jsonl').read_text().splitlines()]
    if len(journal) != len(plan['jobs']) or any(x['status'] != 'EXECUTED' or x['returncode'] != 0 for x in journal):
        raise ValueError('Missing or failed job')
    samples = {x['index']: x for x in plan['samples']}; output = []; llrs = []
    for job, event in zip(plan['jobs'], journal):
        jid = job['job_id']; result = json.loads((RUN / (jid + '.json')).read_text()); path = RUN / (jid + '.npz')
        if event['job_id'] != jid or result['job_id'] != jid or result['plan_sha256'] != plan['plan_sha256']:
            raise ValueError('Job identity mismatch')
        if sha(path) != result['array_sha256'] or sha(RUN / (jid + '.log')) != event['log_sha256']:
            raise ValueError('Raw arrays or log modified')
        sample = samples[job['index']]
        with np.load(path, allow_pickle=False) as arrays:
            payload = arrays['tx_payload']
            if hash_array(payload) != sample['payload_sha256'] or hash_array(arrays['iq']) != sample['iq_sha256']:
                raise ValueError('IQ or payload identity changed')
            for obs in result['observations']:
                label = obs['label']; llr = arrays[label + '_llr']
                verify_observation(payload, arrays[label + '_payload'], arrays[label + '_crc'], obs['measurement'])
                if hash_array(llr) != obs['llr_sha256']: raise ValueError('LLR hash mismatch')
            if job['mode'] == 'reverse':
                llrs.append({'index': job['index'], **compare_scaled_llrs(arrays['clean_llr'], arrays['biased_llr'], 10 ** (-36 / 10))})
        log = (RUN / (jid + '.log')).read_text(errors='replace')
        if 'NVIDIA H20' not in log or 'libcuphy_ldpc.so' not in log: raise ValueError('Runtime preflight missing')
        output.append({'job_id': jid, 'index': job['index'], 'mode': job['mode'],
                       'plan_sha256': plan['plan_sha256'], 'input_iq_sha256': sample['iq_sha256'],
                       'current_payload_sha256': sample['payload_sha256'], 'observations': result['observations'],
                       'array_sha256': result['array_sha256'], 'scope': 'RAW_ARRAYS_AND_OBSERVATIONS_RECHECKED',
                       'core_runtime_qualification': 'NOT_ASSESSED'})
    OUT.mkdir(parents=True, exist_ok=True)
    common = {'run_id': plan['run_id'], 'plan_sha256': plan['plan_sha256'], 'source_sha256': plan['source_sha256'],
              'execution_source': 'REAL_GPU', 'new_process_per_job': True,
              'historical_payload_identity': 'NOT_INDEPENDENTLY_VERIFIABLE',
              'current_iq_and_payload': 'HASH_VERIFIED_AGAINST_PREVIOUS_CURRENT_RUN',
              'statistical_inference': 'NOT_VALID_FOR_SELECTED_REVERSAL_SAMPLES'}
    replay_path = OUT / 'pusch_noise_llr_replay.json'
    replay = json.loads(replay_path.read_text()) if replay_path.is_file() else None
    replay_info = {'decoder_on_scaled_saved_llr': 'NOT_EXECUTED'}
    if replay and replay.get('qualification') == 'SCOPED_ARRAYS_AND_OUTPUTS_RECHECKED' and replay.get('source_sha256') == plan['source_sha256']:
        replay_info = {'decoder_on_scaled_saved_llr': 'EXECUTED_SEPARATE_RUN',
                       'decoder_replay_run_id': replay['run_id'], 'decoder_replay_evidence': replay_path.name}
    for name, obj in [('pusch_noise_order_controls.json', common | {'records': [x for x in output if x['mode'] == 'reverse']}),
                      ('pusch_noise_process_controls.json', common | {'records': [x for x in output if x['mode'] != 'reverse']}),
                      ('pusch_noise_llr_analysis.json', common | {'records': llrs} | replay_info)]:
        (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'jobs': len(output), 'indices': sorted(samples), 'qualification': 'SCOPED_ARRAYS_RECHECKED',
                      'reverse_results': [{'index': x['index'], 'errors': [y['measurement']['bit_errors'] for y in x['observations']]} for x in output if x['mode'] == 'reverse'],
                      'isolated_results': [{'index': x['index'], 'mode': x['mode'], 'errors': x['observations'][0]['measurement']['bit_errors']} for x in output if x['mode'] != 'reverse']}))


if __name__ == '__main__':
    main()
