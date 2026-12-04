"""Use supported pyAerial component APIs for bounded BG and decoder observations."""
import hashlib
import json
from pathlib import Path
import sys

import cupy as cp
import numpy as np
from aerial import pycuphy
from aerial.util.cuda import CudaStream
from aerial.phy5g.ldpc import CrcChecker,CrcEncoder,LdpcDecoder,LdpcEncoder
from aerial.phy5g.ldpc.util import get_base_graph,get_code_block_size
from nr_ai_qa.qa.oracle import geometry,segmented_reference


def main():
    folder=Path(sys.argv[1]);plan=json.loads((folder/'plan.json').read_text())
    body={k:v for k,v in plan.items() if k!='plan_sha256'}
    if hashlib.sha256(json.dumps(body,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()!=plan['plan_sha256']:
        raise ValueError('Plan hash mismatch')
    if hashlib.sha256(Path(__file__).read_bytes()).hexdigest()!=plan['worker_sha256']:raise ValueError('Worker hash mismatch')
    stream=CudaStream();encoder=LdpcEncoder(puncturing=True,max_num_code_blocks=1,cuda_stream=stream);arrays={};records=[]
    for index,item in enumerate(plan['boundary_points']):
        a=item['A'];rate=item['R'];geo=geometry(a,rate)
        if geo.count!=1:raise ValueError('Unsupported multi-CB component input')
        rng=np.random.default_rng(item['seed']);block=np.zeros((geo.k,1),dtype=np.float32,order='F')
        block[:geo.k_prime,0]=rng.integers(0,2,size=geo.k_prime,dtype=np.uint8)
        encoded=encoder.encode(code_blocks=[block],tb_sizes=[a],code_rates=[rate],redundancy_versions=[0])[0]
        stream.synchronize();native_n=int(encoder.pycuphy_ldpc_encoder.get_cb_size())
        if native_n!=geo.n or encoded.shape!=(geo.n,1) or not np.isin(encoded,[0,1]).all():raise ValueError('Independent geometry or binary output failed')
        key='point_'+str(index);arrays[key+'_input']=block;arrays[key+'_encoded']=encoded
        records.append({'A':a,'R':rate,'seed':item['seed'],'input_scope':'SYNTHETIC_COMPONENT_ONLY',
            'independent_bg':geo.bg,'independent_K':geo.k,'independent_Zc':geo.z,'independent_N':geo.n,
            'native_N':native_n,'python_bg':get_base_graph(a,rate),'python_K':get_code_block_size(a,rate),
            'encoded_shape':list(encoded.shape),'geometry_check':True,'binary_check':True,
            'parity_matrix_check':'NOT_ASSESSED'})
    cfg=plan['decoder_control'];a=cfg['A'];rate=cfg['R'];geo=geometry(a,rate)
    payload=np.random.default_rng(cfg['seed']).integers(0,256,size=a//8,dtype=np.uint8)
    crc=CrcEncoder(max_num_tbs=1,cuda_stream=stream);source=crc.encode(tb_inputs=[payload],tb_sizes=[a],code_rates=[rate])[0]
    reference=segmented_reference(payload,geo)
    if source.shape!=(geo.k,1) or not np.array_equal(source[:geo.k_prime],reference):raise ValueError('Independent TB CRC/segmentation mismatch')
    full_encoder=LdpcEncoder(puncturing=False,max_num_code_blocks=1,cuda_stream=stream)
    coded=full_encoder.encode(code_blocks=[source],tb_sizes=[a],code_rates=[rate],redundancy_versions=[0])[0]
    stream.synchronize();llr=np.asfortranarray((1.0-2.0*coded.astype(np.float32))*10.0)
    native=LdpcDecoder(num_iterations=10,cuda_stream=stream);wrapper=LdpcDecoder(num_iterations=10,cuda_stream=stream)
    with stream:device=cp.array(llr,dtype=cp.float16,order='F')
    raw=native.pycuphy_ldpc_decoder.decode([pycuphy.CudaArrayHalf(device)],[np.uint32(a)],[np.float32(rate)],[np.uint32(0)],[np.uint32(len(llr))])
    with stream:raw=cp.array(raw[0]).get(order='F')
    wrapped=wrapper.decode(input_llrs=[llr],tb_sizes=[a],code_rates=[rate],redundancy_versions=[0],rate_match_lengths=[len(llr)])[0]
    stream.synchronize();checker=CrcChecker(cuda_stream=stream)
    recovered,crc_out=checker.check_crc(input_bits=[wrapped],tb_sizes=[a],code_rates=[rate]);stream.synchronize()
    if recovered[0].shape!=payload.shape:raise ValueError('Decoded payload shape mismatch')
    errors=int(np.unpackbits(recovered[0]^payload).sum());prefix_equal=bool(np.array_equal(raw[:len(wrapped)],wrapped))
    arrays.update(decoder_payload=payload,decoder_source=source,decoder_encoded=coded,decoder_llr=llr,
                  decoder_raw=raw,decoder_wrapped=wrapped,decoder_recovered=recovered[0],decoder_crc=np.asarray(crc_out[0]))
    decoder={'A':a,'R':rate,'seed':cfg['seed'],'scope':'UNSCHEDULED_COMPONENT_ONLY',
        'independent_bg':geo.bg,'independent_K':geo.k,'python_K':get_code_block_size(a,rate),
        'raw_shape':list(raw.shape),'wrapper_shape':list(wrapped.shape),'raw_wrapper_prefix_equal':prefix_equal,
        'independent_crc_source_match':True,'payload_bit_errors':errors,'tb_crc':int(np.asarray(crc_out[0]).item()),
        'decoder_independent_success_contract':'NOT_ESTABLISHED','scheduled_path_impact':'NOT_ESTABLISHED'}
    stream.synchronize();path=folder/'private_arrays.npz';np.savez_compressed(path,**arrays)
    result={'run_id':plan['run_id'],'plan_sha256':plan['plan_sha256'],'boundary_records':records,'decoder':decoder,
            'arrays_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'scope':'Direct SDK component diagnostics; parity matrix and scheduled receiver impact not verified'}
    (folder/'worker_result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'boundary_points':len(records),'decoder_bit_errors':errors,'tb_crc':decoder['tb_crc']}))


if __name__=='__main__':main()
