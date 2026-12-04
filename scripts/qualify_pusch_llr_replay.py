"""Recheck raw replay input/output and bound it to frozen plan and original arrays."""
import hashlib
import json
from pathlib import Path
import numpy as np

from nr_ai_qa.qa.runner import hash_array
from nr_ai_qa.regression.provenance import digest
from scripts.budgeted_gpu_pytest import canonical_plan_sha

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / 'reports/final_investigation/pusch-llr-replay-20261204-r2'
PRIOR = ROOT / 'reports/final_investigation/pusch-reversal-controls-20261203-r2/private_arrays.npz'


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    plan = json.loads((FOLDER / 'plan.json').read_text())
    if plan['plan_sha256'] != canonical_plan_sha({k: v for k, v in plan.items() if k != 'plan_sha256'}): raise ValueError('Plan changed')
    if digest(json.loads((FOLDER / 'source_manifest_before.json').read_text())) != plan['source_sha256'] or digest(json.loads((FOLDER / 'source_manifest_after.json').read_text())) != plan['source_sha256']:
        raise ValueError('Source changed')
    if sha(PRIOR) != plan['prior_arrays_sha256']: raise ValueError('Prior evidence modified')
    events = [json.loads(x) for x in (FOLDER / 'journal.jsonl').read_text().splitlines()]
    if len(events) != 9: raise ValueError('Incomplete journal')
    samples = {x['index']: x for x in plan['samples']}; records = []
    with np.load(PRIOR, allow_pickle=False) as prior:
        for job, event in zip(plan['jobs'], events):
            jid = job['job_id']; path = FOLDER / (jid + '.npz'); result = json.loads((FOLDER / (jid + '.json')).read_text())
            if event['job_id'] != jid or event['returncode'] != 0 or event['status'] != 'EXECUTED' or sha(FOLDER / (jid + '.log')) != event['log_sha256']:
                raise ValueError('Execution journal or log mismatch')
            if result['job_id'] != jid or result['plan_sha256'] != plan['plan_sha256'] or result['array_sha256'] != sha(path):
                raise ValueError('Case evidence mismatch')
            sample = samples[job['index']]; prefix = str(job['index'])
            clean = prior[prefix + '_clean_llr']; biased = prior[prefix + '_biased_llr']
            expected = {'clean': clean, 'biased': biased,
                        'scaled_clean': (clean.astype(np.float32) * (10 ** (-36 / 10))).astype(np.float16)}[job['mode']]
            with np.load(path, allow_pickle=False) as arr:
                tx, rx, crc, llr = arr['tx_payload'], arr['decoded_payload'], arr['crc'], arr['input_llr']
                if hash_array(tx) != sample['payload_sha256'] or not np.array_equal(llr, expected) or hash_array(llr) != result['llr_sha256']:
                    raise ValueError('Input binding mismatch')
                if tx.shape != rx.shape or int(np.unpackbits(tx ^ rx).sum()) != result['payload_bit_errors'] or crc.tolist() != result['crc']:
                    raise ValueError('Decoder output differs from summary')
            log = (FOLDER / (jid + '.log')).read_text(errors='replace')
            if 'NVIDIA H20' not in log or 'libcuphy_ldpc.so' not in log: raise ValueError('Runtime preflight missing')
            records.append({**result, 'raw_arrays_and_payload_rechecked': True, 'core_runtime_qualification': 'NOT_ASSESSED'})
    out = {'run_id': plan['run_id'], 'plan_sha256': plan['plan_sha256'], 'source_sha256': plan['source_sha256'],
           'source': 'REAL_GPU', 'records': records, 'actual_gpu_receives': 9, 'reserved_slots': 9,
           'scope': 'Saved equalizer LLR replay through pyAerial derate/decode/CRC, each in fresh process',
           'synthetic_scaling': 'APPROXIMATE_EQUIVALENCE_ONLY', 'historical_payload_identity': 'NOT_INDEPENDENTLY_VERIFIABLE',
           'population_claim': 'NOT_ASSESSED', 'qualification': 'SCOPED_ARRAYS_AND_OUTPUTS_RECHECKED'}
    (ROOT / 'docs/final_completion/pusch_noise_llr_replay.json').write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'qualification': out['qualification'], 'records': len(records),
                      'errors': {str(i): {r['mode']: r['payload_bit_errors'] for r in records if r['index'] == i} for i in (22, 24, 42)}}))


if __name__ == '__main__': main()
