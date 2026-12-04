"""Independently recheck private arrays and recorded paired observations."""
import hashlib
import json
from pathlib import Path

import numpy as np
from nr_ai_qa.qa.pusch_oracle import llr_difference
from nr_ai_qa.qa.runner import hash_array
from nr_ai_qa.regression.provenance import digest

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'reports/final_investigation/pusch-reversal-controls-20261203-r2'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    plan=json.loads((FOLDER/'plan.json').read_text());result=json.loads((FOLDER/'worker_result.json').read_text());execution=json.loads((FOLDER/'execution.json').read_text())
    before=json.loads((FOLDER/'source_manifest_before.json').read_text());after=json.loads((FOLDER/'source_manifest_after.json').read_text())
    if (result['plan_sha256']!=plan['plan_sha256'] or execution['plan_sha256']!=plan['plan_sha256'] or
        not execution['source_unchanged'] or digest(before)!=digest(after) or digest(before)!=plan['source_sha256'] or execution['returncode']!=0):
        raise ValueError('Execution/source binding failed')
    arrays_file=FOLDER/'private_arrays.npz'
    if result['arrays_sha256']!=sha(arrays_file):raise ValueError('Array hash mismatch')
    records=result['records'];expected={x['index']:x for x in plan['samples']}
    if len(records)!=3 or {x['index'] for x in records}!=set(expected):raise ValueError('Pair set mismatch')
    with np.load(arrays_file,allow_pickle=False) as arrays:
        for row in records:
            prefix=str(row['index']);item=expected[row['index']];iq=arrays[prefix+'_iq'];payload=arrays[prefix+'_payload']
            if hash_array(iq)!=row['iq_sha256'] or row['iq_sha256']!=item['historical_iq_sha256'] or hash_array(payload)!=row['payload_sha256']:
                raise ValueError('IQ or payload binding mismatch')
            c=arrays[prefix+'_clean_llr'];b=arrays[prefix+'_biased_llr'];r=arrays[prefix+'_repeat_llr']
            if llr_difference(c,b)!=row['llr_difference'] or llr_difference(c,r)!=row['clean_repeat_difference']:
                raise ValueError('LLR comparison mismatch')
            if int(np.count_nonzero(np.signbit(c)!=np.signbit(b)))!=row['llr_sign_flip_count'] or int(np.count_nonzero(np.signbit(c)!=np.signbit(r)))!=row['clean_repeat_sign_flip_count']:
                raise ValueError('LLR sign count mismatch')
            for label in ('clean','biased','repeat'):
                decoded=arrays[prefix+'_'+label+'_payload']
                if decoded.shape!=payload.shape or int(np.unpackbits(payload^decoded).sum())!=row['observations'][label]['bit_errors']:
                    raise ValueError('Payload bit-error mismatch')
    log=(FOLDER/'container.log').read_text(errors='replace')
    if any(x not in log for x in ('NVIDIA H20','580.126.09','libcuphy.so => /opt/nvidia/cuBB/build-pyaerial-x86/','libcuphy_ldpc.so => /opt/nvidia/cuBB/build-pyaerial-x86/')):
        raise ValueError('Runtime log binding incomplete')
    out={'run_id':plan['run_id'],'plan_sha256':plan['plan_sha256'],'source_sha256':plan['source_sha256'],
         'historical_result_sha256':plan['historical_result_sha256'],'execution_source':'REAL_GPU','records':records,
         'arrays_sha256':result['arrays_sha256'],'worker_result_sha256':sha(FOLDER/'worker_result.json'),
         'execution_sha256':sha(FOLDER/'execution.json'),'rechecked':['SOURCE_PRE_POST','PLAN','IQ_HASH','PAYLOAD_BITWISE','LLR_DIFFERENCE','LLR_SIGN_COUNTS','RUNTIME_LOG'],
         'qualification':'SCOPED_ARRAY_AND_OBSERVATION_RECHECKED','core_runtime_qualification':'NOT_ASSESSED',
         'limitations':['Historical payload hash unavailable; identical historical TB identity is not independently proven.',
                        'CRC values are recorded SDK outputs; raw CRC arrays are not separately saved.',
                        'Three selected pairs cannot establish population performance or isolate execution-order effects.'],
         'gpu_slots_reserved':9}
    out_path=ROOT/'docs/final_investigation/pusch_reversal_reproduction.json';out_path.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'qualification':out['qualification'],'records':len(records),'historical_iq_matches':sum(x['historical_iq_match'] for x in records)}))


if __name__=='__main__':main()
