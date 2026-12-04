"""Feed one recorded or scaled LLR tensor through supported pyAerial decode APIs."""
import hashlib
import json
from pathlib import Path
import sys

import cupy as cp
import numpy as np
from nr_ai_qa.adapters.pusch_adapter import PyAerialPuschAdapter
from nr_ai_qa.coverage.partitions import build_case
from nr_ai_qa.qa.runner import hash_array


def main():
    folder = Path(sys.argv[1]); job_id = sys.argv[2]
    plan = json.loads((folder / 'plan.json').read_text())
    body = {k: v for k, v in plan.items() if k != 'plan_sha256'}
    if hashlib.sha256(json.dumps(body, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest() != plan['plan_sha256']:
        raise ValueError('Plan changed')
    if hashlib.sha256(Path(__file__).read_bytes()).hexdigest() != plan['worker_sha256']:
        raise ValueError('Worker changed')
    job, = [x for x in plan['jobs'] if x['job_id'] == job_id]
    sample, = [x for x in plan['samples'] if x['index'] == job['index']]
    prior = Path(plan['prior_arrays_path'])
    if hashlib.sha256(prior.read_bytes()).hexdigest() != plan['prior_arrays_sha256']:
        raise ValueError('Prior arrays changed')
    prefix = str(job['index'])
    with np.load(prior, allow_pickle=False) as raw:
        payload = raw[prefix + '_payload'].copy()
        clean = raw[prefix + '_clean_llr'].copy(); biased = raw[prefix + '_biased_llr'].copy()
        if hash_array(raw[prefix + '_iq']) != sample['iq_sha256'] or hash_array(payload) != sample['payload_sha256']:
            raise ValueError('Frame identity mismatch')
    if job['mode'] == 'clean': llr = clean
    elif job['mode'] == 'biased': llr = biased
    else: llr = (clean.astype(np.float32) * (10 ** (-36 / 10))).astype(np.float16)
    case = build_case(case_id='REVERSAL-' + prefix, mcs=4, num_prbs=32, seed=sample['seed'], snr_db=-3.5, samples=1)
    if case.model_dump(mode='json') != sample['case']: raise ValueError('Case mismatch')
    adapter = PyAerialPuschAdapter()
    try:
        _, config = adapter.configs(case)
        pipeline = adapter.receiver('separable', case.num_rx_ant)
        with adapter.stream:
            gpu_llr = cp.array(llr, order='F')
        # Each SDK method owns its stream context; CUDA stream contexts are not reentrant.
        coded = pipeline.derate_match.derate_match(input_llrs=[gpu_llr], pusch_configs=[config])
        blocks = pipeline.decoder.decode(input_llrs=coded, pusch_configs=[config])
        tbs, crcs = pipeline.crc_checker.check_crc(input_bits=blocks, pusch_configs=[config])
        adapter.stream.synchronize()
        host = lambda x: x.get(order='F') if isinstance(x, cp.ndarray) else np.asarray(x)
        decoded = host(tbs[0]); crc = host(crcs[0]); coded_host = host(coded[0]); block_host = host(blocks[0])
        if decoded.shape != payload.shape or decoded.dtype != np.uint8:
            raise ValueError('Unexpected decoded TB shape or dtype')
        errors = int(np.unpackbits(decoded ^ payload).sum())
    finally:
        adapter.close()
    array_path = folder / (job_id + '.npz')
    np.savez_compressed(array_path, input_llr=llr, derate_llr=coded_host, decoded_cb=block_host,
                        tx_payload=payload, decoded_payload=decoded, crc=crc)
    result = {'job_id': job_id, 'run_id': plan['run_id'], 'plan_sha256': plan['plan_sha256'],
              'index': job['index'], 'mode': job['mode'], 'payload_sha256': sample['payload_sha256'],
              'llr_sha256': hash_array(llr), 'llr_shape': list(llr.shape), 'llr_dtype': str(llr.dtype),
              'derate_shape': list(coded_host.shape), 'decoded_cb_shape': list(block_host.shape),
              'payload_bit_errors': errors, 'crc': crc.tolist(),
              'array_sha256': hashlib.sha256(array_path.read_bytes()).hexdigest(),
              'scale': 10 ** (-36 / 10) if job['mode'] == 'scaled_clean' else None}
    (folder / (job_id + '.json')).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'job_id': job_id, 'payload_bit_errors': errors, 'crc': crc.tolist()}))


if __name__ == '__main__':
    main()
