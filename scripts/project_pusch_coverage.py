"""Create a traceable coverage projection from a qualified PUSCH batch; originals are immutable."""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

from nr_ai_qa.coverage.evidence import canonical_sha256
from nr_ai_qa.coverage.hardening import audit_obligation
from nr_ai_qa.coverage.obligations import load_obligations
from nr_ai_qa.coverage.planner import candidate_obligations
from nr_ai_qa.coverage.probe_pipeline import verify_probe
from nr_ai_qa.qa.runner import ROOT
from nr_ai_qa.regression.case_qualification import qualify_case
from nr_ai_qa.regression.execution_plan import validate_plan
from nr_ai_qa.regression.provenance import digest


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def registered_targets(entry, case, known):
    return sorted(set(entry.get('coverage_obligation_ids',[])) & set(candidate_obligations(case)) & set(known))


def project(run_id):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,40}',run_id):
        raise ValueError('Invalid run ID')
    source=ROOT/'reports/regression_v2'/run_id
    plan=json.loads((source/'execution_plan.json').read_text());validate_plan(plan)
    summary=json.loads((source/'qualification_summary.json').read_text())
    core=json.loads((source/'core_runtime_qualification.json').read_text())
    if (summary['execution_status']!='EXECUTED' or not summary['source_unchanged'] or
            summary['plan_sha256']!=plan['plan_sha256'] or core['status']!='CORE_RUNTIME_QUALIFIED'):
        raise ValueError('Source batch did not qualify')
    if json.loads((source/'source_manifest.json').read_text()) != json.loads((source/'source_manifest_after.json').read_text()):
        raise ValueError('Core source manifest changed')
    model_path=ROOT/'specs/coverage_models/pusch.yaml';model_sha=sha(model_path)
    _,declared=load_obligations(model_path)
    obligations={o.obligation_id:o.model_dump(mode='json') for o in declared}
    gpu=json.loads((source/'pusch_gpu_results.json').read_text())
    if gpu['status']!='COMPLETED' or any(c['returncode']!=0 for c in gpu['commands']):
        raise ValueError('Original GPU command did not complete')
    entries={e['case_id']:e for e in plan['entries']}
    if [r['case_id'] for r in gpu['records']]!=[e['case_id'] for e in plan['entries']]:
        raise ValueError('Original results differ from frozen plan')
    model_probe=digest({'registry':plan['registry_sha256']})
    probe_root=ROOT/'reports/investigation'/('v242-probe-'+run_id)/'rounds/round_01'
    probes=verify_probe(probe_root,model_probe,[e['input'] for e in plan['entries']])
    root=ROOT/'reports/coverage_v2'/(run_id+'-projection');root.mkdir(parents=True,exist_ok=False)
    records=[];audits=[];mapping=[]
    for row in gpu['records']:
        cid=row['case_id'];entry=entries[cid];case=entry['input']
        q=qualify_case(row,case,project=ROOT)
        if not q['qualified'] or not set(entry['required_oracles'])<=set(q['observed_oracles']):
            raise ValueError('Case oracle or original evidence invalid: '+cid)
        targets=registered_targets(entry,case,obligations)
        original=(ROOT/row['evidence_path']).resolve()
        if not original.is_relative_to((ROOT/'reports/ai').resolve()) or not original.is_file():
            raise ValueError('Original evidence path invalid')
        raw=json.loads(original.read_text())
        if raw['test_parameters']!=case or raw['case_id']!=cid:
            raise ValueError('Original case input mismatch')
        runner=root/'cases'/cid/'runner';evidence=runner/'evidence';evidence.mkdir(parents=True)
        for suffix in ('.npz','.case.json'):
            path=original.parent/(cid+suffix)
            if not path.is_file():raise ValueError('Original raw evidence missing: '+cid+suffix)
            shutil.copyfile(path,evidence/path.name)
        (runner/'results.json').write_text(json.dumps([raw],indent=2)+'\n')
        log=root/'cases'/cid/'container.log'
        original_log=ROOT/gpu['commands'][0]['log'];shutil.copyfile(original_log,log)
        bound=raw|{'v2_binding':{'input_sha256':canonical_sha256(case),'model_sha256':model_sha,
                                 'obligation_ids':targets},'container_returncode':0,
                   'container_log_path':str(log.relative_to(ROOT)),
                   'evidence_path':str((evidence/(cid+'.json')).relative_to(root))}
        (evidence/(cid+'.json')).write_text(json.dumps(bound,sort_keys=True)+'\n')
        records.append(bound)
        for oid in targets:
            result=audit_obligation(bound,root,obligations[oid],case,model_sha,probes[cid])
            audits.append(result)
        mapping.append({'case_id':cid,'original_evidence':row['evidence_path'],'original_sha256':sha(original),
            'projected_evidence_sha256':sha(evidence/(cid+'.json')),'plan_sha256':plan['plan_sha256'],
            'input_sha256':entry['input_sha256'],'targets':targets})
    output={'run_id':run_id,'source_sha256':summary['ldpc_source_sha256'],'core_runtime_status':core['status'],
            'model_sha256':model_sha,'plan_sha256':plan['plan_sha256'],'audits':audits,'mapping':mapping}
    (root/'coverage_projection.json').write_text(json.dumps(output,indent=2)+'\n')
    (root/'obligations.json').write_text(json.dumps(list(obligations.values()),indent=2)+'\n')
    return output


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True)
    print(json.dumps(project(parser.parse_args().run_id)))
