"""Admit registered PUSCH profiles and qualify their real evidence under a fixed budget."""
import argparse
import hashlib
import json
import re
import time
from pathlib import Path

from nr_ai_qa.ldpc.budget import BudgetLedger
from nr_ai_qa.ldpc.cli import source_manifest
from nr_ai_qa.qa.runner import ROOT
from nr_ai_qa.regression.case_registry import registry
from nr_ai_qa.regression.execution_plan import freeze, validate_plan
from nr_ai_qa.regression.provenance import digest

IDS=['P01-GOLDEN','P02-CONSISTENCY','P04-DMRS','P05-NOISE-FAULT']
LEDGER=ROOT/'reports/ldpc_e2e/dashboard-redesign-authorized-200.sqlite'
BUDGET_ID='dashboard-redesign-authorized-200'


def build_plan(run_id='fixture'):
    rows=registry()
    change={'scenario':'harness','run_id':run_id,'source_type':'QUALIFICATION_ONLY'}
    impact={'status':'SCENARIO_ANALYZED','stage':'qualification',
            'mandatory_targets':['pusch_golden','rx_consistency','dmrs','noise_detector']}
    plan=freeze(change,impact,{'selected':IDS},rows)
    validate_plan(plan,rows)
    return plan


def reservations(plan):
    slots={'P01-GOLDEN':1,'P02-CONSISTENCY':9,'P04-DMRS':3,'P05-NOISE-FAULT':24}
    result=[]
    for entry in plan['entries']:
        if entry['case_id'] not in slots:
            raise ValueError('Unregistered PUSCH budget case')
        attempt='ATT-'+digest({'plan':plan['plan_sha256'],'case':entry['case_id']})[:32]
        result.append((attempt,entry['case_id'],plan['plan_sha256'],slots[entry['case_id']],entry['input_sha256'],0))
    probe_hash=digest([e['input_sha256'] for e in plan['entries']])
    result.append(('ATT-'+digest({'plan':plan['plan_sha256'],'case':'SDK-PROBE'})[:32],
                   'SDK-PROBE',plan['plan_sha256'],4,probe_hash,0))
    return result


def run(run_id):
    from nr_ai_qa.regression.batch_execution import execute_profiles
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,40}',run_id):
        raise ValueError('Invalid run ID')
    root=ROOT/'reports/regression_v2'/run_id
    root.mkdir(parents=True,exist_ok=False)
    plan=build_plan(run_id); before=source_manifest(); ldpc_source=digest(before)
    (root/'execution_plan.json').write_text(json.dumps(plan,indent=2)+'\n')
    (root/'ldpc_source_manifest.json').write_text(json.dumps(before,indent=2)+'\n')
    ledger=BudgetLedger(LEDGER,BUDGET_ID,200);entries=reservations(plan)
    ledger.reserve_batch(entries)
    status='UNKNOWN';results=[];error=None
    try:
        results=execute_profiles(plan,plan['entries'],root,time.monotonic()+600)
        status='EXECUTED'
    except Exception as exc:
        status='FAILED';error=type(exc).__name__+': '+str(exc)
    finally:
        for entry in entries: ledger.finish(entry[0],status)
        after=source_manifest()
        (root/'ldpc_source_manifest_after.json').write_text(json.dumps(after,indent=2)+'\n')
        core_path=root/'core_runtime_qualification.json'
        core=json.loads(core_path.read_text()) if core_path.is_file() else {'status':'NOT_EVALUATED'}
        summary={'run_id':run_id,'execution_source':'REAL_GPU','budget_run_id':BUDGET_ID,
            'execution_status':status,'error':error,'plan_sha256':plan['plan_sha256'],
            'ldpc_source_sha256':ldpc_source,'source_unchanged':before==after,
            'core_runtime_status':core['status'],'case_results':results,
            'budget':{k:v for k,v in ledger.snapshot().items() if k!='attempts'},
            'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
        (root/'qualification_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    if status!='EXECUTED' or before!=after or core['status']!='CORE_RUNTIME_QUALIFIED':
        raise RuntimeError('PUSCH qualification not completed: '+str(error))
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True)
    print(json.dumps(run(parser.parse_args().run_id)))
