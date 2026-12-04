"""Measure three source-bound PUSCH paired observations using the existing adapter."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from nr_ai_qa.adapters.pusch_adapter import PyAerialPuschAdapter
from nr_ai_qa.coverage.partitions import build_case
from nr_ai_qa.qa.pusch_oracle import inspect_reception,llr_difference
from nr_ai_qa.qa.runner import hash_array


def main():
    folder=Path(sys.argv[1]);plan=json.loads((folder/'plan.json').read_text())
    body={k:v for k,v in plan.items() if k!='plan_sha256'}
    raw=json.dumps(body,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
    if hashlib.sha256(raw).hexdigest()!=plan['plan_sha256']:raise ValueError('Plan hash mismatch')
    if hashlib.sha256(Path(__file__).read_bytes()).hexdigest()!=plan['worker_sha256']:raise ValueError('Worker hash mismatch')
    adapter=PyAerialPuschAdapter();arrays={};records=[]
    try:
        for sample in plan['samples']:
            case=build_case(case_id='REVERSAL-'+str(sample['index']),mcs=4,num_prbs=32,seed=sample['seed'],snr_db=-3.5,samples=1)
            if case.model_dump(mode='json')!=sample['case']:raise ValueError('Registered input differs from frozen plan')
            tx,rx=adapter.configs(case);frame=adapter.prepare(case,0,tx);iq=frame.iq.get();iq_sha=hash_array(iq)
            if iq_sha!=sample['historical_iq_sha256']:raise ValueError('Historical IQ hash mismatch at '+str(sample['index']))
            clean=adapter.receive(frame,rx,path='separable',capture=True)
            biased=adapter.receive(frame,rx,path='separable',capture=True,noise_offset_db=36.0)
            repeat=adapter.receive(frame,rx,path='separable',capture=True)
            observations={name:inspect_reception(frame.payload,r) for name,r in [('clean',clean),('biased',biased),('repeat',repeat)]}
            if any(not obs['valid_output'] for obs in observations.values()):raise ValueError('Receiver output contract failed')
            c=clean.intermediate['llrs'];b=biased.intermediate['llrs'];r=repeat.intermediate['llrs']
            if c.shape!=b.shape or c.shape!=r.shape or not all(np.isfinite(x).all() for x in (c,b,r)):
                raise ValueError('LLR shape or finiteness mismatch')
            prefix=str(sample['index'])
            arrays.update({prefix+'_iq':iq,prefix+'_payload':frame.payload,prefix+'_clean_llr':c,
                           prefix+'_biased_llr':b,prefix+'_repeat_llr':r,
                           prefix+'_clean_payload':clean.payloads[0],prefix+'_biased_payload':biased.payloads[0],
                           prefix+'_repeat_payload':repeat.payloads[0]})
            records.append({'index':sample['index'],'seed':sample['seed'],'iq_sha256':iq_sha,
                'historical_iq_match':True,'payload_sha256':hash_array(frame.payload),
                'same_frame_three_receives':True,'observations':observations,
                'llr_difference':llr_difference(c,b),'clean_repeat_difference':llr_difference(c,r),
                'clean_mean_abs_llr':float(np.mean(np.abs(c.astype(np.float32)))),
                'biased_mean_abs_llr':float(np.mean(np.abs(b.astype(np.float32)))),
                'llr_sign_flip_count':int(np.count_nonzero(np.signbit(c)!=np.signbit(b))),
                'clean_repeat_sign_flip_count':int(np.count_nonzero(np.signbit(c)!=np.signbit(r))),
                'noise_delta_db':(biased.intermediate['applied_noise_db']-clean.intermediate['applied_noise_db']).tolist()})
    finally:adapter.close()
    path=folder/'private_arrays.npz';np.savez_compressed(path,**arrays)
    result={'run_id':plan['run_id'],'plan_sha256':plan['plan_sha256'],'records':records,
            'arrays_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'scope':'Three historical-IQ hash-matched single-frame paired controls; TB identity not independently bound to a historical payload hash.',
            'statistical_conclusion':'NOT_ASSESSED','product_defect':'NOT_ESTABLISHED'}
    (folder/'worker_result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'samples':len(records),'historical_iq_matches':sum(x['historical_iq_match'] for x in records)}))


if __name__=='__main__':main()
