"""One process, one frozen PUSCH order or isolated-receiver control."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from nr_ai_qa.adapters.pusch_adapter import PyAerialPuschAdapter
from nr_ai_qa.coverage.partitions import build_case
from nr_ai_qa.qa.pusch_oracle import inspect_reception
from nr_ai_qa.qa.runner import hash_array


def main():
    folder = Path(sys.argv[1]); job_id = sys.argv[2]
    plan = json.loads((folder / 'plan.json').read_text())
    body = {k: v for k, v in plan.items() if k != 'plan_sha256'}
    actual = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()
    if actual != plan['plan_sha256'] or hashlib.sha256(Path(__file__).read_bytes()).hexdigest() != plan['worker_sha256']:
        raise ValueError('Frozen plan or worker changed')
    job, = [x for x in plan['jobs'] if x['job_id'] == job_id]
    sample, = [x for x in plan['samples'] if x['index'] == job['index']]
    case = build_case(case_id='REVERSAL-' + str(sample['index']), mcs=4, num_prbs=32,
                      seed=sample['seed'], snr_db=-3.5, samples=1)
    if case.model_dump(mode='json') != sample['case']:
        raise ValueError('Frozen case changed')
    sequence = {'reverse': [('biased', 36.), ('clean', 0.), ('biased_repeat', 36.)],
                'clean_only': [('clean', 0.)], 'biased_only': [('biased', 36.)]}[job['mode']]
    adapter = PyAerialPuschAdapter(); arrays = {}; observations = []
    try:
        tx, rx = adapter.configs(case)
        frame = adapter.prepare(case, 0, tx)
        iq = frame.iq.get(); payload = frame.payload
        if hash_array(iq) != sample['iq_sha256'] or hash_array(payload) != sample['payload_sha256']:
            raise ValueError('Frame differs from previous current-run IQ or payload')
        arrays.update(iq=iq, tx_payload=payload)
        for label, bias in sequence:
            received = adapter.receive(frame, rx, path='separable', capture=True, noise_offset_db=bias)
            observation = inspect_reception(payload, received)
            if not observation['valid_output']:
                raise ValueError('Invalid receiver output')
            llr = received.intermediate['llrs']
            if not np.isfinite(llr).all():
                raise ValueError('Non-finite LLR')
            arrays[label + '_llr'] = llr
            arrays[label + '_payload'] = received.payloads[0]
            arrays[label + '_crc'] = received.crc
            observations.append({'label': label, 'bias_db': bias, 'measurement': observation,
                                 'llr_sha256': hash_array(llr),
                                 'llr_mean_abs': float(np.mean(np.abs(llr.astype(np.float32)))),
                                 'applied_noise_db': received.intermediate['applied_noise_db'].tolist()})
    finally:
        adapter.close()
    path = folder / (job_id + '.npz'); np.savez_compressed(path, **arrays)
    result = {'job_id': job_id, 'run_id': plan['run_id'], 'plan_sha256': plan['plan_sha256'],
              'index': job['index'], 'mode': job['mode'], 'iq_sha256': sample['iq_sha256'],
              'payload_sha256': sample['payload_sha256'], 'observations': observations,
              'array_sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
    (folder / (job_id + '.json')).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'job_id': job_id, 'receives': len(observations)}))


if __name__ == '__main__':
    main()
