"""Freeze and run three historical-IQ-bound PUSCH reversal controls."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

from nr_ai_qa.ai.gpu_execution import GpuExecutor
from nr_ai_qa.coverage.partitions import build_case
from nr_ai_qa.ldpc.cli import source_manifest
from nr_ai_qa.regression.provenance import digest
from scripts.budgeted_gpu_pytest import allocate,canonical_plan_sha,ledger_set

ROOT=Path(__file__).resolve().parents[1]
RUN='pusch-reversal-controls-20261203-r2'
FOLDER=ROOT/'reports/final_investigation'/RUN


def prepare():
    if FOLDER.exists():raise ValueError('Run ID already exists')
    manifest=json.loads((ROOT/'docs/final_investigation/final_evidence_manifest.json').read_text())
    refs=[x for x in manifest['files'] if x['experiment_id']=='NOISE-STAT' and x['private_path'].endswith('/result.json')]
    if len(refs)!=1 or hashlib.sha256(Path(refs[0]['private_path']).read_bytes()).hexdigest()!=refs[0]['sha256']:
        raise ValueError('Historical result binding missing')
    from nr_ai_qa.investigation.reconcile import verify_experiment
    # result is rounds/round_02/NOISE-STAT/result.json; run root is four parents above.
    historical=Path(refs[0]['private_path']).parents[3]
    identity=json.loads((historical/'run_identity.json').read_text())
    verify_experiment(historical,Path(refs[0]['private_path']).parent,identity)
    previous=json.loads((ROOT/'docs/final_investigation/pusch_noise_pairs.json').read_text())
    samples=[x for x in previous['pairs'] if x['outcome']=='FAIL_PASS']
    if len(samples)!=3 or {x['index'] for x in samples}!={22,24,42}:raise ValueError('Historical reversal set mismatch')
    original=json.loads(Path(refs[0]['private_path']).read_text()); original_by_index={x['index']:x for x in original['frames']}
    entries=[]
    for sample in samples:
        raw=original_by_index[sample['index']]
        if raw['iq_sha256']!=sample['iq_sha256'] or raw['seed']!=sample['seed'] or not raw['clean_payload_error'] or raw['biased_payload_error']:
            raise ValueError('Historical pair projection mismatch')
        case=build_case(case_id='REVERSAL-'+str(sample['index']),mcs=4,num_prbs=32,seed=sample['seed'],snr_db=-3.5,samples=1)
        entries.append({'index':sample['index'],'seed':sample['seed'],'historical_iq_sha256':sample['iq_sha256'],
            'historical_clean_errors':sample['clean_bit_errors'],'historical_biased_errors':sample['biased_bit_errors'],
            'case':case.model_dump(mode='json')})
    worker=ROOT/'scripts/pusch_reversal_worker.py'
    body={'run_id':RUN,'source_sha256':digest(source_manifest()),'samples':entries,'gpu_slots':9,
        'sdk_commit':'4f65f97c1d5f701ce911f7dda8f1b1f3f0c7693c',
        'platform_image_id':'sha256:fe79b31fe1703d6dbca78c72fa4463b0192804c97fb45f97d8ce740513affa24',
        'worker_sha256':hashlib.sha256(worker.read_bytes()).hexdigest(),
        'driver_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'container_runner_sha256':hashlib.sha256((ROOT/'scripts/run_qa_container.sh').read_bytes()).hexdigest(),
        'oracle':['IQ_HASH_EXACT','PAYLOAD_BITWISE','TB_CRC','CLEAN_REPEAT_LLR_DIFFERENCE'],
        'historical_result_sha256':refs[0]['sha256'],
        'scope':'Three deterministic history-bound inputs; no statistical performance inference'}
    plan=body|{'plan_sha256':canonical_plan_sha(body)}
    FOLDER.mkdir(parents=True,mode=0o700);(FOLDER/'plan.json').write_text(json.dumps(plan,indent=2)+'\n');(FOLDER/'worker.py').write_bytes(worker.read_bytes())
    print(json.dumps({'run_id':RUN,'plan_sha256':plan['plan_sha256'],'gpu_slots':9,'samples':len(entries)}))


def execute():
    plan=json.loads((FOLDER/'plan.json').read_text());body={k:v for k,v in plan.items() if k!='plan_sha256'}
    if plan['plan_sha256']!=canonical_plan_sha(body):raise ValueError('Plan hash mismatch')
    if plan['run_id']!=RUN or plan['source_sha256']!=digest(source_manifest()):raise ValueError('Source binding mismatch')
    if plan['driver_sha256']!=hashlib.sha256(Path(__file__).read_bytes()).hexdigest() or plan['worker_sha256']!=hashlib.sha256((FOLDER/'worker.py').read_bytes()).hexdigest():raise ValueError('Worker binding mismatch')
    if plan['container_runner_sha256']!=hashlib.sha256((ROOT/'scripts/run_qa_container.sh').read_bytes()).hexdigest():raise ValueError('Container runner mismatch')
    if (FOLDER/'started.json').exists():raise ValueError('Existing attempt requires manual review')
    reg=ROOT/'reports/final_investigation/final-regression-20261203-r1';input_sha=canonical_plan_sha({'samples':plan['samples']})
    ledger=allocate(reg/'budget.lock',ledger_set(reg),RUN+'-attempt-1','PUSCH-REVERSAL-CONTROLS',plan['plan_sha256'],9,input_sha)
    (FOLDER/'started.json').write_text(json.dumps({'status':'RESERVED','authorization':ledger.run_id,'slots':9},indent=2)+'\n')
    (FOLDER/'source_manifest_before.json').write_text(json.dumps(source_manifest(),indent=2)+'\n')
    worker=(FOLDER/'worker.py').relative_to(ROOT).as_posix();folder=FOLDER.relative_to(ROOT).as_posix()
    code='import runpy; runpy.run_path('+repr(worker)+',run_name="__main__")'
    argv=['scripts/run_qa_container.sh','-c',code,folder]
    env={k:os.environ[k] for k in ('PATH','HOME','LANG','LC_ALL') if k in os.environ};cid=FOLDER/'container.cid';env['NRQA_CONTAINER_CIDFILE']=str(cid)
    start=time.monotonic();status='UNKNOWN';rc=None
    with (FOLDER/'container.log').open('w') as stream:
        try:
            with subprocess.Popen(argv,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True) as proc:
                try:rc=proc.wait(timeout=600)
                except (subprocess.TimeoutExpired,KeyboardInterrupt):GpuExecutor._cancel(proc,cid,stream,env);raise
            status='EXECUTED' if rc==0 else 'FAILED'
        finally:ledger.finish(RUN+'-attempt-1',status)
    (FOLDER/'source_manifest_after.json').write_text(json.dumps(source_manifest(),indent=2)+'\n')
    result={'status':status,'returncode':rc,'plan_sha256':plan['plan_sha256'],'input_sha256':input_sha,
            'source_unchanged':plan['source_sha256']==digest(source_manifest()),'duration_seconds':round(time.monotonic()-start,3),
            'log_sha256':hashlib.sha256((FOLDER/'container.log').read_bytes()).hexdigest(),'evidence_qualification':'NOT_ASSESSED'}
    (FOLDER/'execution.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','execute']);a=p.parse_args()
    prepare() if a.action=='prepare' else execute()
