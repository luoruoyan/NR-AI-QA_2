import argparse
import json
import hashlib
from pathlib import Path
from collections import Counter
from nr_ai_qa.ldpc.model import build_model, verify_selection
from nr_ai_qa.ldpc.qualification import qualify, verify_fault_arrays
from nr_ai_qa.ldpc.cli import source_manifest, file_hash
from nr_ai_qa.qa.runner import ROOT
from nr_ai_qa.regression.provenance import digest

base=ROOT; reports=base/'reports/ldpc_v1'
parser=argparse.ArgumentParser(description='Re-verify and aggregate same-source LDPC runs')
parser.add_argument('--run-id',required=True)
parser.add_argument('--runs',nargs='+',required=True)
args=parser.parse_args()
if not args.run_id.replace('-', '').replace('_', '').isalnum(): raise ValueError('Invalid run ID')
names=args.runs
if len(names)!=len(set(names)) or any(not n.replace('-', '').replace('_', '').isalnum() for n in names): raise ValueError('Invalid or duplicate component runs')
paths=[reports/n for n in names]
def read(p,n): return json.loads((p/n).read_text())
def write(p,obj): p.write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
identities=[read(p,'run_identity.json') for p in paths]
for key in ('source_sha256','oracle_sha256','model_sha256','policy_sha256','sdk_commit'):
    if len({x[key] for x in identities})!=1: raise ValueError('Identity mismatch: '+key)
if digest(source_manifest())!=identities[0]['source_sha256']: raise ValueError('Current source differs')
if not all(read(p,'core_runtime_qualification.json')['status']=='CORE_RUNTIME_QUALIFIED' for p in paths): raise ValueError('Runtime not qualified')
bundle=build_model()
if digest(bundle['model'])!=identities[0]['model_sha256']: raise ValueError('Model mismatch')
rows=[]
for p in paths:
    for r in read(p,'gpu_results.json'):
        ev=(base/r['evidence_id']).resolve()
        if not ev.is_relative_to(p.resolve()) or file_hash(ev)!=r['evidence_sha256']: raise ValueError('Evidence hash mismatch')
        if json.loads(ev.read_text())!=r['result']: raise ValueError('Evidence record mismatch')
        case=r['result']['test_parameters']
        if digest(case)!=r['input_sha256']: raise ValueError('Input mismatch')
        if r['record_valid'] is not True: raise ValueError('Invalid evidence record')
        if case['test_type']=='fault' and r['result']['status']=='EXPECTED_DETECTION':
            raw=(ev.parent / (r['case_id']+'.npz')).resolve()
            if not raw.is_relative_to(p.resolve()) or file_hash(raw)!=r['array_sha256']: raise ValueError('Array hash mismatch')
            if not verify_fault_arrays(case,r['result'],raw): raise ValueError('Fault arrays disagree')
        matched=set(verify_selection(bundle,[r['case_id']]))
        q=qualify(case,r['result'],[x for x in bundle['obligations'] if x['obligation_id'] in matched])
        if q!=r['qualification']: raise ValueError('Qualification mismatch')
        rows.append(r | {'source_run_id':p.name})
if len({r['case_id'] for r in rows})!=len(rows): raise ValueError('Duplicate cases')
qualified={oid for r in rows for oid in r['qualification']['qualified_obligations']}
exercised={oid for r in rows if r['result']['actual_result'].get('gpu_execution_started') is True for oid in verify_selection(bundle,[r['case_id']])}
coverage={}
for category in sorted({x['category'] for x in bundle['obligations']}):
    obs=[x for x in bundle['obligations'] if x['category']==category]
    coverage[category]={'target_count':len(obs),'exercised_count':sum(x['obligation_id'] in exercised for x in obs),
        'verified_count':sum(x['obligation_id'] in qualified for x in obs),
        'gaps':[x['obligation_id'] for x in obs if x['obligation_id'] not in qualified]}
out=reports/args.run_id;out.mkdir(exist_ok=False)
summary={'run_id':out.name,'component_run_ids':names,'source_sha256':identities[0]['source_sha256'],
         'core_status':'CORE_RUNTIME_QUALIFIED','gpu_cases':len(rows),'coverage':coverage,'status':'PARTIAL_COVERAGE',
         'status_counts':dict(Counter(r['qualification']['status'] for r in rows)),'live_api_calls':0}
for filename,value in [('workflow_summary.json',summary),('gpu_results.json',rows),('coverage_matrix.json',coverage),
                       ('requirements.json',bundle['requirements']),('candidate_pool.json',bundle['candidates']),
                       ('coverage_obligations.json',bundle['obligations']),('coverage_model.json',bundle['model']),
                       ('investigation.json',read(paths[0],'investigation.json')),('ai_risk_requests.json',read(paths[0],'ai_risk_requests.json')),
                       ('regression_candidates.json',read(paths[0],'regression_candidates.json')),
                       ('source_manifest.json',source_manifest()),('source_manifest_after.json',source_manifest()),
                       ('aggregation_manifest.json',{'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'component_runs':names}),
                       ('component_run_manifests.json',[{'run_id':p.name,'identity':ident,'core_sha256':file_hash(p/'core_runtime_qualification.json'),
                         'results_sha256':file_hash(p/'gpu_results.json'),'summary_sha256':file_hash(p/'workflow_summary.json')} for p,ident in zip(paths,identities)]),
                       ('coverage_gaps.json',{k:v['gaps'] for k,v in coverage.items()})]: write(out/filename,value)
print(json.dumps({'cases':len(rows),'status':summary['status_counts'],'coverage':{k:[v['verified_count'],v['target_count']] for k,v in coverage.items()}},indent=2))
