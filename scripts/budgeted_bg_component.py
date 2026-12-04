"""Freeze and run bounded BG component diagnostics using existing SDK APIs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

from nr_ai_qa.ai.gpu_execution import GpuExecutor
from nr_ai_qa.ldpc.cli import source_manifest
from nr_ai_qa.qa.oracle import geometry
from nr_ai_qa.regression.provenance import digest
from scripts.budgeted_gpu_pytest import allocate,canonical_plan_sha,ledger_set

ROOT=Path(__file__).resolve().parents[1]
RUN='bg-component-controls-20261203-r1'
FOLDER=ROOT/'reports/final_investigation'/RUN


def prepare():
    if FOLDER.exists():raise ValueError('Run ID already exists')
    points=[]
    for a in (3823,3824,3825):
        for rate in (0.6699,0.67,0.6701):
            geo=geometry(a,rate)
            if geo.count!=1:raise ValueError('Component input has unsupported CB count')
            points.append({'A':a,'R':rate,'seed':382467+len(points),'input_scope':'SYNTHETIC_COMPONENT_ONLY'})
    worker=ROOT/'scripts/bg_component_worker.py'
    body={'run_id':RUN,'source_sha256':digest(source_manifest()),'boundary_points':points,
        'decoder_control':{'A':3824,'R':0.67,'seed':382468},'gpu_slots':14,
        'historical_boundary_result_sha256':'ccd5985a0d4519b18c53684b177567d43e6853f1a7728f4e7556d2b7c56df953',
        'sdk_commit':'4f65f97c1d5f701ce911f7dda8f1b1f3f0c7693c',
        'platform_image_id':'sha256:fe79b31fe1703d6dbca78c72fa4463b0192804c97fb45f97d8ce740513affa24',
        'worker_sha256':hashlib.sha256(worker.read_bytes()).hexdigest(),
        'driver_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'container_runner_sha256':hashlib.sha256((ROOT/'scripts/run_qa_container.sh').read_bytes()).hexdigest(),
        'oracle':['INDEPENDENT_GEOMETRY','INDEPENDENT_TB_CRC_SEGMENTATION','PAYLOAD_BITWISE','SDK_CRC_OBSERVATION'],
        'scope':'Direct component-only APIs; full parity and scheduled receiver impact not verified'}
    plan=body|{'plan_sha256':canonical_plan_sha(body)}
    FOLDER.mkdir(parents=True,mode=0o700);(FOLDER/'plan.json').write_text(json.dumps(plan,indent=2)+'\n');(FOLDER/'worker.py').write_bytes(worker.read_bytes())
    print(json.dumps({'run_id':RUN,'plan_sha256':plan['plan_sha256'],'gpu_slots':14,'boundary_points':len(points)}))


def execute():
    plan=json.loads((FOLDER/'plan.json').read_text());body={k:v for k,v in plan.items() if k!='plan_sha256'}
    if plan['plan_sha256']!=canonical_plan_sha(body):raise ValueError('Plan hash mismatch')
    if plan['run_id']!=RUN or plan['source_sha256']!=digest(source_manifest()):raise ValueError('Source binding mismatch')
    if plan['driver_sha256']!=hashlib.sha256(Path(__file__).read_bytes()).hexdigest() or plan['worker_sha256']!=hashlib.sha256((FOLDER/'worker.py').read_bytes()).hexdigest():raise ValueError('Worker binding mismatch')
    if plan['container_runner_sha256']!=hashlib.sha256((ROOT/'scripts/run_qa_container.sh').read_bytes()).hexdigest():raise ValueError('Container runner mismatch')
    if (FOLDER/'started.json').exists():raise ValueError('Existing attempt requires manual review')
    reg=ROOT/'reports/final_investigation/final-regression-20261203-r1';input_sha=canonical_plan_sha({'points':plan['boundary_points'],'decoder':plan['decoder_control']})
    ledger=allocate(reg/'budget.lock',ledger_set(reg),RUN+'-attempt-1','BG-COMPONENT-CONTROLS',plan['plan_sha256'],14,input_sha)
    (FOLDER/'started.json').write_text(json.dumps({'status':'RESERVED','authorization':ledger.run_id,'slots':14},indent=2)+'\n')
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
