"""Copy verified synthetic experiment arrays and publish redacted investigation records.

Run only on the original evidence server. No SDK code, binary, credential, raw
HTTP headers, or unreviewed private log is copied. Original source files remain.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil

import numpy as np
from scripts.verify_reproducibility_evidence import redact_text, sha

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / 'reports/final_investigation'
OUT = ROOT / 'evidence/reproducibility'
DOCS = ROOT / 'docs'
SENSITIVE_KEYS = {'api_key', 'apikey', 'authorization', 'authorization_header', 'access_token', 'password', 'secret', 'headers'}
RUNS = {
    'bg-component-controls-20261203-r1': 'ldpc_bg_boundary',
    'noise-live-redesign-20261203-r1': 'pusch_noise/controlled_fault',
    'pusch-reversal-controls-20261203-r2': 'pusch_noise/reproduction',
    'pusch-order-process-20261204-r1': 'pusch_noise/order_controls',
    'pusch-llr-replay-20261204-r1': 'pusch_noise/llr_replay_failed_attempt',
    'pusch-llr-replay-20261204-r2': 'pusch_noise/llr_replay',
    'final-regression-20261203-r1': 'regression',
}
AI_NAMES = {
    '2e5a6bbf3d0e41ef8de3e6f2f3cdd900':'noise_initial_advice',
    'a355a6c928af4ccc881345252fa00043':'noise_redesign',
    'bb2009ed15f44fa58eb50c260208cf35':'noise_experiment_feedback',
    '5905b7296b2b4f4bb89065444fabe513':'noise_reproduction_feedback',
    '73bf8903aa124923aa0ed13cb96ff898':'bg_boundary_feedback',
    'f018ecc468f34f2a8342d55caeee526e':'feedback_format_rejection',
    'd58e1b5456114736a7ebfbafd89a5c00':'feedback_budget_rejection',
    '351f09ee80134f44a375fa1095defb8f':'feedback_first_attempt',
    '7390e9da9a8043c0a80246e93f099757':'feedback_fact_review',
    'cdfc7d71104c4f328ff571b82ef7826d':'feedback_validated',
}


def load(path): return json.loads((ROOT / path).read_text())


def clean(value, secrets):
    if isinstance(value, dict):
        return {k: ('[REDACTED]' if k.lower() in SENSITIVE_KEYS else clean(v,secrets)) for k,v in value.items()}
    if isinstance(value,list): return [clean(v,secrets) for v in value]
    if isinstance(value,str): return redact_text(value,secrets)[0]
    return value


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    # Credential values are used only for in-memory redaction; never persisted.
    secrets = [os.environ.get(k,'') for k in ('DASHSCOPE_API_KEY','OPENAI_API_KEY','GITHUB_TOKEN','GH_TOKEN')]
    keyfile=Path.home()/'.nr-ai-qa-dashscope-key'
    if keyfile.is_file(): secrets.append(keyfile.read_text().strip())
    artifacts=[]
    def publish(source, relative, kind, expected=None, transform=None, meta=None):
        source=Path(source); raw=source.read_bytes(); original=hashlib.sha256(raw).hexdigest()
        if expected and original!=expected: raise ValueError('Original hash mismatch: '+str(source.relative_to(ROOT)))
        target=OUT/relative;target.parent.mkdir(parents=True,exist_ok=True)
        if transform is None:
            target.write_bytes(raw)
        else: target.write_bytes(transform(raw))
        item={'kind':kind,'public_path':relative,'original_path':source.relative_to(ROOT).as_posix(),
              'original_sha256':original,'public_sha256':sha(target),'size_bytes':target.stat().st_size,
              'byte_identical':raw==target.read_bytes()}
        if meta:item.update(meta)
        artifacts.append(item)
    # Each binary array is bound to a previously recorded artifact hash.
    bg=load('docs/final_investigation/bg_current_component_results.json')
    rev=load('docs/final_investigation/pusch_reversal_reproduction.json')
    fault=load('docs/final_investigation/live_gpu_noise_result.json')
    array_sources=[
        (REPORTS/bg['run_id']/'private_arrays.npz','arrays/ldpc_bg_boundary/scan_and_decoder.npz',bg,bg['arrays_sha256']),
        (REPORTS/rev['run_id']/'private_arrays.npz','arrays/pusch_noise/reproduction_three_frames.npz',rev,rev['arrays_sha256']),
        (REPORTS/fault['run_id']/'runner/evidence/PUSCH-NOISE-LIVE-REDESIGN-R1.npz','arrays/pusch_noise/controlled_fault_frame.npz',fault,fault['private_array_sha256']),
    ]
    for file,folder in [('pusch_noise_order_controls.json','order_controls'),('pusch_noise_process_controls.json','order_controls'),('pusch_noise_llr_replay.json','llr_replay')]:
        doc=load('docs/final_completion/'+file)
        for row in doc['records']:
            array_sources.append((REPORTS/doc['run_id']/(row['job_id']+'.npz'),f"arrays/pusch_noise/{folder}/{row['job_id']}.npz",doc,row['array_sha256']))
    for source,relative,doc,expected in array_sources:
        with np.load(source,allow_pickle=False) as arrays:
            fields={}
            for name in arrays.files:
                a=arrays[name]
                if a.dtype.kind not in 'biufc': raise ValueError('Non-numeric or object data not publishable')
                fields[name]={'shape':list(a.shape),'dtype':str(a.dtype)}
        publish(source,relative,'ORIGINAL_ARRAY',expected,meta={'run_id':doc['run_id'],
            'source_sha256':doc.get('source_sha256'),'plan_sha256':doc.get('plan_sha256'),
            'arrays':fields,'scope':'Synthetic project test inputs and recorded component/GPU outputs; no SDK code.'})
    # Publish source-bound coverage arrays, never mixing runs or scenarios.
    # Only individual array field hashes were recorded at execution time; the
    # full NPZ file digest is therefore explicitly computed at publication.
    snapshot=load('data/replay/final_release/snapshot.json')
    for scenario in ('PUSCH','LDPC'):
        rows=snapshot['scenarios'][scenario]['cases']
        index=[]
        for number,row in enumerate(rows,1):
            case=row['case_id'];run=row['run_id'];token=f'case_{number:03d}'
            if scenario=='PUSCH':
                evidence=ROOT/'reports/coverage_v2'/run/row['evidence_id']
                array=ROOT/'reports/coverage_v2'/run/'cases'/case/'runner/evidence'/(case+'.npz')
            else:
                evidence=ROOT/row['evidence_id'];array=evidence.with_suffix('.npz')
            if sha(evidence)!=row['evidence_sha256']: raise ValueError('Case evidence hash mismatch: '+case)
            data=json.loads(evidence.read_text()); actual=data['actual_result']; proof=[]
            with np.load(array,allow_pickle=False) as z:
                fields={}
                for name in z.files:
                    a=z[name]
                    if a.dtype.kind not in 'biufc': raise ValueError('Non-numeric case data: '+case)
                    fields[name]={'shape':list(a.shape),'dtype':str(a.dtype)}
                if scenario=='PUSCH':
                    ref=actual['frames'][0]['iq_sha256']
                    if hashlib.sha256(z['iq'].tobytes()).hexdigest()!=ref: raise ValueError('IQ hash mismatch: '+case)
                    proof.append({'field':'iq','sha256':ref})
                    frame_count=len(actual['frames'])
                else:
                    for field,name in [('payload_sha256','payload_bytes'),('encoded_sha256','encoded'),
                                       ('matched_sha256','matched'),('received_sha256','received_bytes')]:
                        ref=actual[field]
                        if hashlib.sha256(z[name].tobytes()).hexdigest()!=ref: raise ValueError('LDPC field hash mismatch: '+case+'/'+field)
                        proof.append({'field':name,'sha256':ref})
                    frame_count=1
            meta={'scenario':scenario,'case_id':case,'run_id':run,'status':row['status'],
                  'source_sha256':row['source_sha256'],'plan_sha256':row['plan_sha256'],
                  'case_evidence_sha256':row['evidence_sha256'],'arrays':fields,
                  'preexisting_array_field_hashes':proof,'npz_file_hash_scope':'COMPUTED_DURING_PUBLICATION',
                  'recorded_frames':frame_count,'array_frame_scope':'FIRST_SAVED_FRAME_ONLY' if scenario=='PUSCH' else 'RECORDED_CASE_ARRAYS',
                  'qualification_scope':'Original frozen source and recorded case only; no current-source upgrade.'}
            rel=f'arrays/coverage/{scenario.lower()}/{token}.npz'
            publish(array,rel,'ORIGINAL_COVERAGE_ARRAY',meta=meta)
            def case_projection(raw):
                return (json.dumps(clean(json.loads(raw),secrets),ensure_ascii=False,indent=2)+'\n').encode()
            case_rel=f'case_records/{scenario.lower()}/{token}.json'
            publish(evidence,case_rel,'SANITIZED_CASE_RECORD',row['evidence_sha256'],transform=case_projection,
                    meta={'scenario':scenario,'case_id':case,'run_id':run,'source_sha256':row['source_sha256']})
            entry={'case_id':case,'run_id':run,'status':row['status'],'parameters':row.get('parameters',{}),
                   'array':rel,'case_record':case_rel,'recorded_frames':frame_count,
                   'array_scope':meta['array_frame_scope'],'case_evidence_sha256':row['evidence_sha256']}
            index.append(entry)
            if scenario=='PUSCH':
                log=ROOT/'reports/coverage_v2'/run/'cases'/case/'container.log'
                if not log.exists(): raise ValueError('Missing coverage log: '+case)
                def case_log(raw): return redact_text(raw.decode('utf-8',errors='replace'),secrets)[0].encode()
                publish(log,f'logs/coverage/pusch/{token}.txt','SANITIZED_LOG',transform=case_log,
                    meta={'scenario':scenario,'case_id':case,'run_id':run,
                          'scope':'Per-case execution log; original log file hash computed at publication.'})
        def index_projection(_):
            return (json.dumps(index,ensure_ascii=False,indent=2)+'\n').encode()
        publish(ROOT/'data/replay/final_release/snapshot.json',
                f'case_records/{scenario.lower()}/case_index.json','CASE_INDEX',
                transform=index_projection,meta={'scenario':scenario,'scope':'Navigation index derived from public snapshot.'})
    for run,token in [('scientific-ldpc-20261202-r9','first_recorded_batch'),('scientific-ldpc-20261202-r10','second_recorded_batch')]:
        log=ROOT/'reports/ldpc_v1'/run/'round_01_container.log'
        if not log.exists(): raise ValueError('Missing LDPC batch log: '+run)
        def batch_log(raw): return redact_text(raw.decode('utf-8',errors='replace'),secrets)[0].encode()
        publish(log,f'logs/coverage/ldpc/{token}.txt','SANITIZED_LOG',transform=batch_log,
                meta={'scenario':'LDPC','run_id':run,'scope':'Batch execution log, not a per-case log; original log hash computed at publication.'})
    # Real test workers are project's own Python scripts; preserve their exact hash.
    for run,alias in [('bg-component-controls-20261203-r1','bg_boundary'),
                      ('pusch-reversal-controls-20261203-r2','pusch_reproduction'),
                      ('pusch-order-process-20261204-r1','pusch_order_and_process'),
                      ('pusch-llr-replay-20261204-r2','pusch_llr_replay')]:
        plan=json.loads((REPORTS/run/'plan.json').read_text()); worker=REPORTS/run/'worker.py'
        text=worker.read_text(); redacted,n=redact_text(text,secrets)
        if n or redacted!=text: raise ValueError('Worker needs manual rights/secret review: '+run)
        publish(worker,'runners/'+alias+'.py','ORIGINAL_TEST_RUNNER',plan['worker_sha256'],meta={'run_id':run,'plan_sha256':plan['plan_sha256']})
    nodes=load('docs/final_completion/full_regression_node_inventory.json')
    node_by_hash={x['node_log_sha256']:x for x in nodes}
    for run,alias in RUNS.items():
        folder=REPORTS/run
        journal={}
        journal_path=folder/'journal.jsonl'
        if journal_path.exists():
            journal={x['job_id']:x for x in map(json.loads,journal_path.read_text().splitlines()) if x.get('log_sha256')}
        execution_path=folder/'execution.json'
        execution=json.loads(execution_path.read_text()) if execution_path.exists() else {}
        for source in sorted(folder.glob('*.log')):
            original=sha(source); info={};expected=None
            if run=='final-regression-20261203-r1':
                info=node_by_hash.get(original)
                if not info: raise ValueError('Unbound regression log: '+source.name)
                expected=info['node_log_sha256']; dest='node_'+source.name.split('-')[0]+'.txt'
                info={'node_id':info['node_id'],'test_type':info['test_type'],'scenario':info['scenario'],
                      'case_evidence_qualification':info['evidence_qualification']}
            elif source.name=='container.log':
                expected=execution.get('log_sha256');dest='container.txt'
                if not expected: raise ValueError('Missing execution log hash: '+run)
            else:
                job=journal.get(source.stem)
                if not job: raise ValueError('Missing journal for job: '+source.name)
                expected=job['log_sha256'];dest=source.stem+'.txt';info={'job_id':source.stem,'execution_status':job['status']}
            def sanitize_log(raw):
                text=raw.decode('utf-8',errors='replace');return redact_text(text,secrets)[0].encode()
            publish(source,f'logs/{alias}/{dest}','SANITIZED_LOG',expected,transform=sanitize_log,
                    meta={'run_id':run,'scope':'Node log is execution evidence only, not per-case qualification.',**info})
    # JUnit is retained separately from logs, bound to each original node hash.
    junit_by_hash={x['junit_sha256']:x for x in nodes}
    for source in sorted((REPORTS/'final-regression-20261203-r1').glob('*.xml')):
        original=sha(source);info=junit_by_hash.get(original)
        if not info: raise ValueError('Unbound JUnit: '+source.name)
        def sanitize_xml(raw):
            return redact_text(raw.decode('utf-8',errors='strict'),secrets)[0].encode()
        publish(source,'junit/regression/node_'+source.name.split('-')[0]+'.xml',
                'SANITIZED_JUNIT',original,transform=sanitize_xml,
                meta={'run_id':'final-regression-20261203-r1','node_id':info['node_id'],
                      'test_type':info['test_type'],'scenario':info['scenario'],
                      'scope':'Node-level JUnit; not per-case oracle qualification.'})
    # Publish only recorded context and actual model response. No invented HTTP request.
    for call_id,name in AI_NAMES.items():
        source=REPORTS/'private'/f'{call_id}.json';raw=json.loads(source.read_text())
        response=raw.get('response'); context=raw.get('context')
        record={'call_id':call_id,'request_context_status':'RECORDED' if context is not None else 'NOT_RECORDED',
                'request_context':context,'model_response':response,'calls':raw.get('calls',[]),
                'recorded_status':raw.get('status','SEE_VALIDATION_RECORD'),
                'accepted':raw.get('accepted'),'rejected':raw.get('rejected'),
                'scope':'Sanitized captured context/response; not the complete HTTP request or a GPU execution.'}
        def sanitize_record(_):
            return (json.dumps(clean(record,secrets),ensure_ascii=False,indent=2)+'\n').encode()
        publish(source,'ai/'+name+'.json','SANITIZED_AI_RECORD',transform=sanitize_record,meta={'call_id':call_id})
    manifest={'schema':'nrqa-reproducibility-evidence','version':1,
              'scope':'Recorded synthetic test inputs and outputs; does not upgrade historical source qualification.',
              'rights_review':'Project-generated synthetic inputs and recorded numerical outputs; user authorized publication. SDK source, binaries, container and standards tables are excluded; SDK and container remain subject to their own terms.',
              'redaction':'Logs and AI records are sanitized; compare original_sha256 and public_sha256. Full HTTP prompts are not asserted to have been captured.',
              'artifacts':artifacts}
    (OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'arrays':sum(x['kind'] in ('ORIGINAL_ARRAY','ORIGINAL_COVERAGE_ARRAY') for x in artifacts),
        'logs':sum(x['kind']=='SANITIZED_LOG' for x in artifacts),
        'case_records':sum(x['kind']=='SANITIZED_CASE_RECORD' for x in artifacts),
        'junit':sum(x['kind']=='SANITIZED_JUNIT' for x in artifacts),
        'ai_records':sum(x['kind']=='SANITIZED_AI_RECORD' for x in artifacts),
        'runners':sum(x['kind']=='ORIGINAL_TEST_RUNNER' for x in artifacts)},ensure_ascii=False))


if __name__ == '__main__':main()
