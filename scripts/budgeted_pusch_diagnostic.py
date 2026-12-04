"""Bounded registered PUSCH noise-fault alternative to a blocked diagnostic."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

from nr_ai_qa.coverage.evidence import canonical_sha256
from nr_ai_qa.coverage.partitions import build_case
from nr_ai_qa.ldpc.cli import source_manifest
from nr_ai_qa.regression.provenance import digest
from nr_ai_qa.ai.gpu_execution import GpuExecutor
from scripts.budgeted_gpu_pytest import allocate,canonical_plan_sha,ledger_set

ROOT=Path(__file__).resolve().parents[1]
RUN='noise-live-redesign-20261203-r1'
FOLDER=ROOT/'reports/final_investigation'/RUN


def prepare():
    if FOLDER.exists():raise ValueError('Run ID already exists')
    case=build_case(case_id='PUSCH-NOISE-LIVE-REDESIGN-R1',mcs=4,num_prbs=32,test_type='noise_fault',
        seed=230100,snr_db=20.0,samples=8,requirement_ids=['NR-PUSCH-MCS-TBS','NR-PUSCH-MAPPING','SDK-PUSCH-IO','MODEL-PUSCH-FAULTS']).model_dump(mode='json')
    advice=json.loads((ROOT/'docs/final_investigation/live_noise_redesign.json').read_text())
    if not any(x['experiment_id']=='NOISE-NUMERIC' for x in advice['accepted']):raise ValueError('Validated AI recommendation missing')
    body={'run_id':RUN,'source_sha256':digest(source_manifest()),'input_sha256':canonical_sha256(case),
        'case':case,'gpu_slots':24,'expected_oracle':'PAIRED_LLR_DIFFERENCE',
        'scope':'registered PUSCH noise_fault alternative; not a replay of historical original inputs',
        'ai_response_sha256':advice['response_sha256'],'sdk_commit':'4f65f97c1d5f701ce911f7dda8f1b1f3f0c7693c',
        'platform_image_id':'sha256:fe79b31fe1703d6dbca78c72fa4463b0192804c97fb45f97d8ce740513affa24',
        'driver_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'container_runner_sha256':hashlib.sha256((ROOT/'scripts/run_qa_container.sh').read_bytes()).hexdigest()}
    plan=body|{'plan_sha256':canonical_plan_sha(body)}
    FOLDER.mkdir(parents=True,mode=0o700);(FOLDER/'case.json').write_text(json.dumps(case,indent=2)+'\n')
    (FOLDER/'plan.json').write_text(json.dumps(plan,indent=2)+'\n')
    print(json.dumps({'run_id':RUN,'plan_sha256':plan['plan_sha256'],'input_sha256':plan['input_sha256'],'gpu_slots':24}))


def execute():
    plan=json.loads((FOLDER/'plan.json').read_text());case=json.loads((FOLDER/'case.json').read_text())
    if plan['plan_sha256']!=canonical_plan_sha({k:v for k,v in plan.items() if k!='plan_sha256'}):raise ValueError('Plan hash mismatch')
    if plan['run_id']!=RUN or plan['case']!=case or canonical_sha256(case)!=plan['input_sha256']:raise ValueError('Input binding mismatch')
    if plan['source_sha256']!=digest(source_manifest()) or plan['driver_sha256']!=hashlib.sha256(Path(__file__).read_bytes()).hexdigest():raise ValueError('Source mismatch')
    if plan['container_runner_sha256']!=hashlib.sha256((ROOT/'scripts/run_qa_container.sh').read_bytes()).hexdigest():raise ValueError('Container runner mismatch')
    if (FOLDER/'started.json').exists():raise ValueError('Existing attempt requires manual review')
    regression=ROOT/'reports/final_investigation/final-regression-20261203-r1';ledgers=ledger_set(regression)
    ledger=allocate(regression/'budget.lock',ledgers,RUN+'-attempt-1',case['case_id'],plan['plan_sha256'],24,plan['input_sha256'])
    (FOLDER/'started.json').write_text(json.dumps({'status':'RESERVED','authorization':ledger.run_id,'slots':24},indent=2)+'\n')
    (FOLDER/'source_manifest_before.json').write_text(json.dumps(source_manifest(),indent=2)+'\n')
    output=(FOLDER/'runner').relative_to(ROOT).as_posix();case_path=(FOLDER/'case.json').relative_to(ROOT).as_posix()
    argv=['scripts/run_qa_container.sh','-m','nr_ai_qa.cli','--json',case_path,'--out',output,'--capture-passing-arrays','--runtime-inventory']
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
    result={'status':status,'returncode':rc,'plan_sha256':plan['plan_sha256'],'input_sha256':plan['input_sha256'],
            'source_unchanged':plan['source_sha256']==digest(source_manifest()),'duration_seconds':round(time.monotonic()-start,3),
            'log_sha256':hashlib.sha256((FOLDER/'container.log').read_bytes()).hexdigest(),
            'evidence_qualification':'NOT_ASSESSED'}
    (FOLDER/'execution.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','execute']);a=p.parse_args()
    prepare() if a.action=='prepare' else execute()
