"""Recheck the new component geometry and decoder evidence from saved arrays."""
import hashlib
import json
from pathlib import Path
import numpy as np
from nr_ai_qa.qa.oracle import geometry,segmented_reference
from nr_ai_qa.regression.provenance import digest

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'reports/final_investigation/bg-component-controls-20261203-r1'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    plan=json.loads((FOLDER/'plan.json').read_text());result=json.loads((FOLDER/'worker_result.json').read_text());execution=json.loads((FOLDER/'execution.json').read_text())
    before=json.loads((FOLDER/'source_manifest_before.json').read_text());after=json.loads((FOLDER/'source_manifest_after.json').read_text())
    if (result['plan_sha256']!=plan['plan_sha256'] or execution['plan_sha256']!=plan['plan_sha256'] or
        not execution['source_unchanged'] or digest(before)!=digest(after) or digest(before)!=plan['source_sha256'] or execution['returncode']!=0):
        raise ValueError('Execution/source binding failed')
    arrays_file=FOLDER/'private_arrays.npz'
    if result['arrays_sha256']!=sha(arrays_file):raise ValueError('Array hash mismatch')
    if len(result['boundary_records'])!=len(plan['boundary_points']) or len(plan['boundary_points'])!=9:raise ValueError('Boundary set incomplete')
    with np.load(arrays_file,allow_pickle=False) as arrays:
        for i,(row,point) in enumerate(zip(result['boundary_records'],plan['boundary_points'])):
            if any(row[k]!=point[k] for k in ('A','R','seed')):raise ValueError('Boundary input mismatch')
            geo=geometry(row['A'],row['R']);block=arrays['point_'+str(i)+'_input'];coded=arrays['point_'+str(i)+'_encoded']
            rng=np.random.default_rng(row['seed']);expected=np.zeros((geo.k,1),dtype=np.float32,order='F')
            expected[:geo.k_prime,0]=rng.integers(0,2,size=geo.k_prime,dtype=np.uint8)
            if not np.array_equal(block,expected) or coded.shape!=(geo.n,1) or not np.isin(coded,[0,1]).all():raise ValueError('Boundary arrays invalid')
            if (row['independent_bg'],row['independent_K'],row['independent_Zc'],row['native_N'])!=(geo.bg,geo.k,geo.z,geo.n):raise ValueError('Geometry mismatch')
        d=result['decoder'];geo=geometry(d['A'],d['R']);payload=arrays['decoder_payload'];source=arrays['decoder_source']
        raw=arrays['decoder_raw'];wrapped=arrays['decoder_wrapped'];recovered=arrays['decoder_recovered'];crc=arrays['decoder_crc']
        if not np.array_equal(source[:geo.k_prime],segmented_reference(payload,geo)):raise ValueError('Independent CRC/segmentation mismatch')
        if (list(raw.shape)!=d['raw_shape'] or list(wrapped.shape)!=d['wrapper_shape'] or
            bool(np.array_equal(raw[:len(wrapped)],wrapped))!=d['raw_wrapper_prefix_equal'] or
            int(np.unpackbits(recovered^payload).sum())!=d['payload_bit_errors'] or int(crc.item())!=d['tb_crc']):
            raise ValueError('Decoder output mismatch')
    log=(FOLDER/'container.log').read_text(errors='replace')
    if any(x not in log for x in ('NVIDIA H20','580.126.09','libcuphy.so => /opt/nvidia/cuBB/build-pyaerial-x86/','libcuphy_ldpc.so => /opt/nvidia/cuBB/build-pyaerial-x86/')):
        raise ValueError('Runtime log binding incomplete')
    out={'run_id':plan['run_id'],'plan_sha256':plan['plan_sha256'],'source_sha256':plan['source_sha256'],
         'execution_source':'REAL_GPU','boundary_records':result['boundary_records'],'decoder':result['decoder'],
         'arrays_sha256':result['arrays_sha256'],'worker_result_sha256':sha(FOLDER/'worker_result.json'),
         'execution_sha256':sha(FOLDER/'execution.json'),'qualification':'SCOPED_GEOMETRY_AND_DECODER_ARRAY_RECHECKED',
         'core_runtime_qualification':'NOT_ASSESSED','gpu_slots_reserved':14,
         'limitations':['Native BG inferred from reported N and independent geometry, without a full parity-matrix check.',
                        'Single decoder input does not establish a universal success contract or scheduled receiver impact.',
                        'Python helper values are recorded SDK outputs; full Core Runtime qualification is separate.']}
    (ROOT/'docs/final_investigation/bg_current_component_results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'qualification':out['qualification'],'boundary_points':len(result['boundary_records']),'decoder_bit_errors':result['decoder']['payload_bit_errors']}))


if __name__=='__main__':main()
