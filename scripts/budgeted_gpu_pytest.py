"""Run a frozen pytest node plan using existing persistent GPU slot ledgers."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import xml.etree.ElementTree as ET

from nr_ai_qa.ldpc.budget import BudgetLedger
from nr_ai_qa.ldpc.cli import source_manifest
from nr_ai_qa.regression.provenance import digest
from nr_ai_qa.ai.gpu_execution import GpuExecutor

ROOT=Path(__file__).resolve().parents[1]
OLD_LEDGER=ROOT/'reports/ldpc_e2e/pusch-full-coverage-authorized-200.sqlite'
RUN='final-regression-20261203-r1'


def canonical_plan_sha(body):
    return hashlib.sha256(json.dumps(body,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()


def validate_plan(plan,root,current_source):
    body={k:v for k,v in plan.items() if k!='plan_sha256'}
    if plan.get('plan_sha256')!=canonical_plan_sha(body):raise ValueError('Invalid plan hash')
    if plan.get('source_sha256')!=current_source:raise ValueError('source changed')
    ids=[]
    for row in plan['nodes']:
        node=row['node_id'];file=node.split('::',1)[0]
        if not node.startswith(('tests/ldpc/','tests/pusch/')) and root==ROOT: raise ValueError('Node outside allowed suite')
        path=(root/file).resolve()
        if not path.is_relative_to(root.resolve()) or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=row['test_file_sha256']:
            raise ValueError('test file changed')
        if type(row['estimated_slots']) is not int or row['estimated_slots']<1:raise ValueError('Invalid node budget')
        ids.append(node)
    if not ids or len(ids)!=len(set(ids)):raise ValueError('Empty or duplicate nodes')


def allocate(lock_path,ledgers,attempt_id,case_id,plan_sha,slots,input_sha):
    lock_path=Path(lock_path);lock_path.parent.mkdir(parents=True,exist_ok=True)
    with lock_path.open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        for ledger in ledgers:
            for row in ledger.snapshot()['attempts']:
                if row['attempt_id']==attempt_id or (row['case_id']==case_id and row['plan_sha256']==plan_sha and row['input_sha256']==input_sha):
                    raise ValueError('Duplicate attempt or execution identity')
        for ledger in ledgers:
            if ledger.snapshot()['remaining_slots']>=slots:
                ledger.reserve(attempt_id,case_id,plan_sha,slots,input_sha,0)
                return ledger
        raise ValueError('GPU budget exhausted or fragmented')


def ledger_set(folder):
    old=BudgetLedger(OLD_LEDGER,'pusch-full-coverage-authorized-200',200)
    blocks=[BudgetLedger(folder/f'authorization_650_block_{i}.sqlite',f'final-regression-650-block-{i}',n)
            for i,n in enumerate((200,200,200,50),1)]
    return [old]+blocks


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--plan',required=True,type=Path)
    parser.add_argument('--authorization-file',required=True,type=Path);args=parser.parse_args()
    plan=json.loads(args.plan.read_text());auth=json.loads(args.authorization_file.read_text())
    if auth!={'authorization_id':'final-regression-extra-650-20261203','additional_gpu_slots':650,'approved_by':'USER','prior_authorization_id':'pusch-full-coverage-authorized-200'}:
        raise ValueError('Authorization binding mismatch')
    source=digest(source_manifest());validate_plan(plan,ROOT,source)
    if plan['run_id']!=RUN or plan['driver_sha256']!=hashlib.sha256(Path(__file__).read_bytes()).hexdigest():raise ValueError('Runner binding mismatch')
    if plan['container_runner_sha256']!=hashlib.sha256((ROOT/'scripts/run_qa_container.sh').read_bytes()).hexdigest():raise ValueError('Container runner changed')
    folder=ROOT/'reports/final_investigation'/RUN
    folder.mkdir(parents=True,exist_ok=True);os.chmod(folder,0o700)
    if (folder/'events.jsonl').exists():raise ValueError('Existing run requires manual review; no automatic resume')
    ledgers=ledger_set(folder)
    if ledgers[0].snapshot()['remaining_slots']!=116 or any(x.snapshot()['used_slots'] for x in ledgers[1:]):
        raise ValueError('Budget changed or new authorization already used; manual review')
    (folder/'plan.json').write_text(json.dumps(plan,indent=2,ensure_ascii=False)+'\n')
    (folder/'source_manifest_before.json').write_text(json.dumps(source_manifest(),indent=2)+'\n')
    events=folder/'events.jsonl';deadline=time.monotonic()+plan['total_timeout_seconds']
    for index,row in enumerate(plan['nodes']):
        if time.monotonic()>=deadline:raise TimeoutError('Total time budget exhausted')
        validate_plan(plan,ROOT,digest(source_manifest()))
        node=row['node_id'];short=hashlib.sha256(node.encode()).hexdigest()[:24]
        input_sha=canonical_plan_sha({'node':node,'test_file_sha256':row['test_file_sha256']})
        attempt=f'{RUN}-{index:03d}';case='NODE-'+short
        ledger=allocate(folder/'budget.lock',ledgers,attempt,case,plan['plan_sha256'],row['estimated_slots'],input_sha)
        log=folder/(f'{index:03d}-{short}.log');xml=folder/(f'{index:03d}-{short}.xml');cid=folder/(f'{index:03d}-{short}.cid')
        relative=xml.relative_to(ROOT).as_posix()
        cmd=['scripts/run_qa_container.sh','-m','pytest','-q','-p','no:cacheprovider','--junitxml',relative,node]
        env={k:os.environ[k] for k in ('PATH','HOME','LANG','LC_ALL') if k in os.environ};env['NRQA_CONTAINER_CIDFILE']=str(cid)
        start=time.monotonic();status='UNKNOWN';rc=None
        print(json.dumps({'event':'START','index':index+1,'total':len(plan['nodes']),'node':node,'reserved_slots':row['estimated_slots'],'authorization':ledger.run_id}),flush=True)
        with log.open('w') as stream:
            try:
                with subprocess.Popen(cmd,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True) as process:
                    try:rc=process.wait(timeout=min(plan['node_timeout_seconds'],max(1,deadline-time.monotonic())))
                    except (subprocess.TimeoutExpired,KeyboardInterrupt):
                        GpuExecutor._cancel(process,cid,stream,env);raise
                status='EXECUTED' if rc==0 else 'FAILED'
            finally:
                ledger.finish(attempt,status)
        try:
            tree=ET.parse(xml); suites=tree.getroot();cases=suites.findall('.//testcase')
            parsed={'cases':len(cases),'failures':len(suites.findall('.//failure')),'errors':len(suites.findall('.//error')),'skipped':len(suites.findall('.//skipped'))}
        except (OSError,ET.ParseError):parsed={'cases':0,'failures':0,'errors':1,'skipped':0}
        entry={'node_id':node,'attempt_id':attempt,'authorization_id':ledger.run_id,'reserved_slots':row['estimated_slots'],
            'returncode':rc,'execution_status':status,'junit':parsed,'plan_sha256':plan['plan_sha256'],'source_sha256':source,
            'duration_seconds':round(time.monotonic()-start,3),'log_sha256':hashlib.sha256(log.read_bytes()).hexdigest(),
            'junit_sha256':hashlib.sha256(xml.read_bytes()).hexdigest() if xml.exists() else None,
            'evidence_qualification':'NOT_ASSESSED'}
        with events.open('a') as stream:stream.write(json.dumps(entry,ensure_ascii=False)+'\n');stream.flush();os.fsync(stream.fileno())
        print(json.dumps({'event':'FINISH','index':index+1,'returncode':rc,'junit':parsed},ensure_ascii=False),flush=True)
        if rc!=0 or parsed['cases']!=1 or parsed['failures'] or parsed['errors'] or parsed['skipped']:
            raise ValueError('Node failed, skipped or lacks a complete report; manual review')
        if digest(source_manifest())!=source:raise ValueError('SOURCE_CHANGED_DURING_RUN')
    (folder/'source_manifest_after.json').write_text(json.dumps(source_manifest(),indent=2)+'\n')
    print(json.dumps({'event':'COMPLETE','nodes':len(plan['nodes']),'evidence_qualification':'NOT_ASSESSED'}),flush=True)


if __name__=='__main__':main()
