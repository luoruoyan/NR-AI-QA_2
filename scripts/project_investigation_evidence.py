"""Project verified historical investigation facts; never copy private arrays."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from nr_ai_qa.investigation.reconcile import verify_experiment

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/final_investigation'


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def write(name,value): (OUT/name).write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--historical-run',required=True,type=Path,help='Private directory of the original qualified investigation run')
    args=parser.parse_args();historical=args.historical_run.resolve()
    OUT.mkdir(parents=True,exist_ok=True)
    identity=json.loads((historical/'run_identity.json').read_text())
    locations={'BG-COMPONENT':'round_01','NOISE-NUMERIC':'round_01','BG-DECODER':'round_02','NOISE-STAT':'round_02'}
    results={eid:verify_experiment(historical,historical/'rounds'/rid/eid,identity) for eid,rid in locations.items()}
    manifest=[]
    for eid,rid in locations.items():
        folder=historical/'rounds'/rid/eid
        for name in ('input.json','result.json','evidence_manifest.json','gpu_completion.json','noise_llr_arrays.npz','bg_decoder_arrays.npz'):
            path=folder/name
            if path.exists():manifest.append({'run_id':identity['run_id'],'experiment_id':eid,'private_path':str(path),
                'sha256':sha(path),'bytes':path.stat().st_size,'public_content':'AGGREGATE_PROJECTION_ONLY'})
    bg=results['BG-COMPONENT']
    rows=[{k:r[k] for k in ('A','R','python_bg','native_bg_evidence','python_crop_K','native_K','Zc','parity_row_zero_weight','flipped_control_weight')} for r in bg['records']]
    write('bg_boundary_scan.json',{'source_run_id':identity['run_id'],'qualification':'HISTORICAL_GPU_VERIFIED',
        'new_gpu_execution':False,'records':rows,'mcs_count':bg['mcs_count'],
        'mcs_in_mismatch_window':bg['mcs_in_mismatch_window'],'threshold_explanation':bg['threshold_explanation']})
    with (OUT/'boundary_scan.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)
    decoder=results['BG-DECODER']
    write('bg_decoder_wrapper_results.json',{'source_run_id':identity['run_id'],'qualification':'HISTORICAL_GPU_VERIFIED',
        'new_gpu_execution':False,**{k:decoder[k] for k in ('A','rate','scope','native_geometry_K','python_crop_K','raw_decoded_shape',
        'wrapper_decoded_shape','source_shape','raw_vs_wrapped_prefix_equal','decoded_vs_source_prefix_equal',
        'tb_bit_errors','tb_payload_equal','crc','arrays_sha256')}})
    stat=results['NOISE-STAT']; pairs=[]
    for row in stat['frames']:
        clean=bool(row['clean_payload_error']); biased=bool(row['biased_payload_error'])
        pairs.append({'index':row['index'],'seed':row['seed'],'iq_sha256':row['iq_sha256'],
            'same_iq_recorded':row['same_iq'],'noise_delta_db':row['noise_delta_db'],
            'clean_bit_errors':row['clean']['bit_errors'],'biased_bit_errors':row['biased']['bit_errors'],
            'clean_crc':row['clean']['crc'],'biased_crc':row['biased']['crc'],
            'clean_llr_mean_abs':row.get('clean_llr_mean_abs'),'biased_llr_mean_abs':row.get('biased_llr_mean_abs'),
            'llr_difference':row.get('llr_difference'),'clean_repeat_difference':row.get('clean_repeat_difference'),
            'clean_llr_sha256':row.get('clean_llr_sha256'),'biased_llr_sha256':row.get('biased_llr_sha256'),
            'clean_llr_shape':row.get('clean_llr_shape'),'clean_llr_dtype':row.get('clean_llr_dtype'),
            'outcome':('FAIL' if clean else 'PASS')+'_'+('FAIL' if biased else 'PASS')})
    if len({p['iq_sha256'] for p in pairs})!=len(pairs): raise ValueError('Duplicate IQ pair')
    write('pusch_noise_pairs.json',{'source_run_id':identity['run_id'],'qualification':'HISTORICAL_GPU_VERIFIED',
        'pairing_status':'RECORDED_SAME_IQ_FULL_INPUT_REPRODUCTION_NOT_VERIFIED','new_gpu_execution':False,
        'config':stat['config'],'injection':stat['injection'],'pairs':pairs})
    write('pusch_noise_statistics.json',{'source_run_id':identity['run_id'],'qualification':'HISTORICAL_GPU_VERIFIED',
        'statistics':stat['paired_statistics'],'pair_counts':{k:sum(x['outcome']==k for x in pairs) for k in ('PASS_PASS','PASS_FAIL','FAIL_PASS','FAIL_FAIL')},
        'limitation':'The qualified historical record establishes the recorded pairing checks; full IQ and payload replay and independent state isolation remain unverified.'})
    numeric=results['NOISE-NUMERIC']
    write('pusch_noise_diagnostics.json',{'source_run_id':identity['run_id'],'qualification':'HISTORICAL_GPU_VERIFIED',
        'config':numeric['config'],'injection':numeric['injection'],'llr_arrays_sha256':numeric['llr_arrays_sha256'],
        'note':'Private numeric-control arrays were verified; arrays for the three statistical reversals are not present in this experiment.',
        'new_gpu_execution':False})
    write('final_evidence_manifest.json',{'source_run_id':identity['run_id'],'qualification':'HISTORICAL_SOURCE_ONLY','files':manifest,
        'method':'Current project verify_experiment rechecks input, result, completion, oracle source and available arrays.',
        'current_source_requalification':'NOT_ESTABLISHED'})
    print(json.dumps({'verified_experiments':sorted(results),'bg_points':len(rows),'noise_pairs':len(pairs),
                      'reversals':sum(x['outcome']=='FAIL_PASS' for x in pairs),'new_gpu_executions':0}))


if __name__=='__main__':main()
