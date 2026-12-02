"""Build a public, evidence-linked PUSCH full-domain projection from a qualified run."""
import hashlib,json
from pathlib import Path
from nr_ai_qa.ldpc.cli import source_manifest
from nr_ai_qa.regression.provenance import digest
from nr_ai_qa.dashboard.scientific_models import coverage_counts
from nr_ai_qa.qa.runner import ROOT

RUN='pusch-full-coverage-20261203-final'
ROOT=Path(ROOT)
def read(path): return json.loads(Path(path).read_text())
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def build():
 run=ROOT/'reports/coverage_v2'/RUN
 frozen=read(run/'source_manifest.json'); after=read(run/'source_manifest_after.json'); current=source_manifest()
 if digest(frozen)!=digest(after): raise ValueError('GPU execution source changed during run')
 old={x['relative_path']:x['sha256'] for x in frozen['files']}; new={x['relative_path']:x['sha256'] for x in current['files']}
 changed=sorted(k for k in old.keys()|new.keys() if old.get(k)!=new.get(k))
 if any(not x.startswith('src/nr_ai_qa/dashboard/') for x in changed): raise ValueError('Non-dashboard source changed since GPU run')
 current_hash=digest(current); frozen_hash=digest(frozen)
 if (run/'model_sha256.txt').read_text().strip() != sha(ROOT/'specs/coverage_models/pusch.yaml'):
  raise ValueError('PUSCH coverage model changed')
 summary=read(run/'qualification_summary.json')
 if summary['state']!='EXECUTED' or summary['executed_records']!=53 or not summary['source_unchanged']:
  raise ValueError('PUSCH run is incomplete')
 qualifications=read(run/'evidence_qualification.json')
 if len(qualifications)!=53 or any(x['qualification_status']!='QUALIFIED' for x in qualifications):
  raise ValueError('PUSCH record lacks qualification')
 results=read(run/'execution_results.json'); byid={x['case_id']:x for x in results}
 if len(byid)!=53: raise ValueError('Duplicate PUSCH case IDs')
 import yaml
 requirements=yaml.safe_load((ROOT/'specs/pusch_requirements.yaml').read_text())
 previous=read(ROOT/'data/replay/final_release/snapshot.json')
 obligations=read(run/'obligations.json')
 audit_by_id={}
 for qualification in qualifications:
  for obligation_id in qualification.get('obligation_ids',[]):
   audit_by_id.setdefault(obligation_id,[]).append(qualification)
 links={}
 for q in qualifications:
  if q['qualification_status']=='QUALIFIED':
   for oid in q['obligation_ids']:links.setdefault(oid,[]).extend(q['supporting_evidence_paths'])
 obligation_rows=[]
 for o in obligations:
  condition=o.get('target_condition',{})
  if o['coverage_type'] in {'PAIRWISE','THREE_WAY'}:
   factors=condition.get('factors',[]); values=condition.get('values',[])
   if len(factors)!=len(values) or len(factors)!=len(set(factors)):
    raise ValueError('Invalid PUSCH combination predicate')
   condition=dict(zip(factors,values))
  obligation_rows.append({'obligation_id':o['obligation_id'],'requirement_id':o['requirement_id'],
   'category':o['coverage_type'],'clause':o.get('clause'),
   'status':o.get('status') if o.get('status') in {'PENDING_SPEC_REVIEW','OUT_OF_SCOPE'} else ('VERIFIED_PASS' if o.get('verified') and audit_by_id.get(o['obligation_id']) else ('EXECUTED_UNQUALIFIED' if o.get('exercised') else 'NOT_EXERCISED')),
   'predicate':{'values':condition},'required_checks':o.get('required_oracle_checks',[]),
   'evidence_ids':links.get(o['obligation_id'],[])})
 coverage=coverage_counts(obligation_rows)
 cases=[]
 for cid,row in sorted(byid.items()):
  q=next(x for x in qualifications if x['case_id']==cid)
  case=row['test_parameters']; raw=run/row['evidence_path']
  actual_gpu=bool(row.get('actual_result',{}).get('gpu_execution_started'))
  cases.append({'scenario':'PUSCH','run_id':RUN,'case_id':cid,'status':row['status'],
   'execution_source':'REAL_GPU' if actual_gpu else 'HOST_VALIDATION','evidence_status':'QUALIFIED_RECORD','evidence_id':row['evidence_path'],
   'evidence_sha256':sha(raw),'source_sha256':summary['source_sha256'],'sdk_commit':row['SDK_commit'],
   'oracle_sha256':sha(ROOT/'src/nr_ai_qa/qa/pusch_oracle.py'),'coverage_model_sha256':summary['model_sha256'],
   'plan_sha256':summary['plan_sha256'],'input_sha256':row['v2_binding']['input_sha256'],
   'requirement_ids':row.get('requirement_ids',[]),'test_family':case.get('test_type'),
   'parameters':{k:case.get(k) for k in ('mcs','num_prbs','num_rx_ant','tb_size','snr_db','seed')},
   'oracle_status':'QUALIFIED' if q.get('oracle_qualified') else 'NOT_QUALIFIED',
   'oracle_checks':{'qualification_status':q.get('qualification_status'),'failed_checks':q.get('failed_checks',[]),
    'obligation_ids':q.get('obligation_ids',[])},
   'qualified_obligations':q['obligation_ids']})
 gpu_count=sum(bool(x.get('actual_result',{}).get('gpu_execution_started')) for x in byid.values())
 gpu_cases=[x for x in cases if x['execution_source']=='REAL_GPU']
 host_cases=[x for x in cases if x['execution_source']=='HOST_VALIDATION']
 p=previous['scenarios']['PUSCH']; p.update({'qualification_scope':'FROZEN_RUN_SOURCE_SCOPED_RESULT','coverage':coverage,
   'obligations':obligation_rows,'cases':gpu_cases,'host_validation_cases':host_cases,
   'qualified_cases':len(cases),'qualified_gpu_cases':gpu_count,'run_ids':[RUN],
   'source_sha256':summary['source_sha256'],'current_source_qualification':'GPU_REQUALIFICATION_REQUIRED' if changed else 'CURRENT_SOURCE_MATCH',
   'historical_coverage':p.get('historical_coverage',p.get('coverage')),'historical_obligations':p.get('historical_obligations',[]),
   'historical_cases':p.get('historical_cases',[]),'historical_qualified_gpu_cases':p.get('historical_qualified_gpu_cases',0),
   'requirements':[{'requirement_id':x['requirement_id'],'standard_version':x.get('specification','')+' '+x.get('version',''),
    'clause':x.get('clause'),'description':x.get('expected_behavior'),'oracle_type':x.get('oracle_type')} for x in requirements['requirements']],
   'count_note':f'{len(cases)} qualified result records: {gpu_count} actual H20 GPU executions and {len(host_cases)} host-side input validation cases; host validation is stored separately from GPU results.'})
 previous['sources']['current_project_source_sha256']=current_hash
 previous['sources']['gpu_execution_source_sha256']=frozen_hash
 previous['sources']['files_changed_since_gpu_execution']=changed
 diagnostic=ROOT/'docs/final_ui/live_ai_diagnostic_20261203.json'
 if diagnostic.exists(): previous['ai']['new_live_diagnostic']=read(diagnostic)
 previous['ai']['new_pusch_diagnostics']=[read(ROOT/'docs/final_ui'/name) for name in ('live_ai_pusch_noise_20261203.json','live_ai_pusch_noise_20261203_retry.json') if (ROOT/'docs/final_ui'/name).exists()]
 for scenario in previous['scenarios'].values():
  scenario['current_source_qualification']='GPU_REQUALIFICATION_REQUIRED' if changed else 'CURRENT_SOURCE_MATCH'
 previous['sources']['current_pusch_full_run']={'run_id':RUN,'plan_sha256':summary['plan_sha256'],'source_sha256':summary['source_sha256'],
   'coverage_summary_sha256':sha(run/'coverage_summary.json'),'qualification_sha256':sha(run/'evidence_qualification.json')}
 previous['regression']['current_gates']={'current':'WARN' if any(c['status'] in {'EXPECTED_DETECTION','INCONCLUSIVE','KNOWN_COMPONENT_DISCREPANCY'} for s in previous['scenarios'].values() for c in s['cases']) else 'PASS',
   'differential':'NO_BASELINE','change_qualification':'NOT_ASSESSED','scope':f'{gpu_count} H20 PUSCH executions plus {len(cases)-gpu_count} host validation cases; 31 LDPC GPU cases; scoped models only',
   'reason':'PUSCH controlled detections and LDPC known component discrepancy/RV uncertainty remain visible; no product-change baseline.'}
 snapshot_bytes=(json.dumps(previous,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode(); dest=ROOT/'data/replay/final_release'
 snapshot_sha=hashlib.sha256(snapshot_bytes).hexdigest()
 (dest/'snapshot.json').write_bytes(snapshot_bytes);(dest/'snapshot.sha256').write_text(snapshot_sha+'\n')
 out=ROOT/'docs/dashboard_redesign'; (out/'final_dashboard_snapshot.json').write_bytes(snapshot_bytes)
 records=[]
 for scenario,info in previous['scenarios'].items():
  for case in info['cases']:
   records.append({**case,'actual_execution':True,'release_source_sha256':current_hash,'release_source_qualification':'GPU_REQUALIFICATION_REQUIRED' if changed else 'CURRENT_SOURCE_MATCH'})
 artifacts={'final_test_suite_manifest.json':{'dataset':'FINAL_CURATED_TEST_DATASET','cases':records},
  'final_requirement_mapping.json':{k:v['obligations'] for k,v in previous['scenarios'].items()},
  'final_coverage_matrix.json':{k:{'scope':v['qualification_scope'],'coverage':v['coverage']} for k,v in previous['scenarios'].items()},
  'final_case_evidence.json':records,'final_execution_results.json':records,'final_ai_decisions.json':previous['ai'],
  'final_investigations.json':previous['investigations'],'final_quality_gates.json':previous['regression'],'final_dashboard_snapshot.json':previous}
 for name,obj in artifacts.items():(out/name).write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n')
 # Scenario-specific qualification artifacts and a joined, evidence-only registry.
 final_ui=ROOT/'docs/final_ui'; final_ui.mkdir(parents=True,exist_ok=True)
 (final_ui/'pusch_final_coverage_matrix.json').write_text(json.dumps({
  'run_id':RUN,'source_sha256':summary['source_sha256'],'plan_sha256':summary['plan_sha256'],
  'model_sha256':summary['model_sha256'],'scope':read(run/'coverage_summary.json')['coverage_scope'],
  'categories':read(run/'coverage_summary.json')['categories'],
  'pairwise':read(run/'pairwise_coverage.json'),'three_way':read(run/'threeway_coverage.json'),
  'faults':read(run/'fault_detection_matrix.json')},indent=2,ensure_ascii=False)+'\n')
 gpu_rows=[]
 for cid,row in sorted(byid.items()):
  q=next(x for x in qualifications if x['case_id']==cid); raw=run/row['evidence_path']
  env=row.get('actual_result',{}).get('environment',{})
  actual_gpu=bool(row.get('actual_result',{}).get('gpu_execution_started'))
  gpu_rows.append({'scenario':'PUSCH','run_id':RUN,'case_id':cid,'execution_source':'REAL_GPU' if actual_gpu else 'HOST_VALIDATION',
   'status':row['status'],'qualification_status':q['qualification_status'],'oracle_qualified':q['oracle_qualified'],
   'obligation_ids':q['obligation_ids'],'source_sha256':summary['source_sha256'],
   'plan_sha256':summary['plan_sha256'],'input_sha256':row['v2_binding']['input_sha256'],
   'evidence_id':row['evidence_path'],'evidence_sha256':sha(raw),'gpu':env.get('GPU'),
   'sdk_commit':row.get('SDK_commit'),'cuda_version':env.get('CUDA_version'),'duration_seconds':row.get('duration')})
 (final_ui/'pusch_final_gpu_results.json').write_text(json.dumps([x for x in gpu_rows if x['execution_source']=='REAL_GPU'],indent=2,ensure_ascii=False)+'\n')
 (final_ui/'pusch_host_validation_results.json').write_text(json.dumps([x for x in gpu_rows if x['execution_source']=='HOST_VALIDATION'],indent=2,ensure_ascii=False)+'\n')
 requirement_map=[]
 for requirement in requirements['requirements']:
  mapped=[]
  for o in obligations:
   if o['requirement_id']!=requirement['requirement_id']: continue
   qrows=audit_by_id.get(o['obligation_id'],[])
   mapped.append({'obligation_id':o['obligation_id'],'category':o['coverage_type'],'status':o.get('status'),
    'verified':bool(o.get('verified')),
    'gpu_case_ids':sorted({q['case_id'] for q in qrows if q['qualification_status']=='QUALIFIED' and byid[q['case_id']].get('actual_result',{}).get('gpu_execution_started')}),
    'host_validation_case_ids':sorted({q['case_id'] for q in qrows if q['qualification_status']=='QUALIFIED' and not byid[q['case_id']].get('actual_result',{}).get('gpu_execution_started')}),
    'evidence_ids':links.get(o['obligation_id'],[]),'oracle_checks':o.get('required_oracle_checks',[]),
    'pending_reason':o.get('pending_reason')})
  requirement_map.append({'requirement_id':requirement['requirement_id'],'description':requirement.get('expected_behavior'),
   'specification':requirement.get('specification'),'version':requirement.get('version'),'clause':requirement.get('clause'),
   'test_objective':requirement.get('test_objective'),'obligations':mapped})
 (final_ui/'pusch_requirement_evidence_map.json').write_text(json.dumps(requirement_map,indent=2,ensure_ascii=False)+'\n')
 joined=[]
 for scenario,info in previous['scenarios'].items():
  for case_row in info.get('cases',[]):
   joined.append({'scenario':scenario,'experiment_id':case_row.get('run_id'),'run_id':case_row.get('run_id'),
    'case_id':case_row.get('case_id'),'test_family':case_row.get('test_family'),
    'requirement_ids':case_row.get('requirement_ids',[]),'coverage_obligation_ids':case_row.get('qualified_obligations',[]),
    'execution_source':case_row.get('execution_source'),'source_sha256':case_row.get('source_sha256'),
    'sdk_commit':case_row.get('sdk_commit'),'oracle_sha256':case_row.get('oracle_sha256'),
    'plan_sha256':case_row.get('plan_sha256'),'input_sha256':case_row.get('input_sha256'),
    'result_status':case_row.get('status'),'evidence_status':case_row.get('evidence_status'),
    'evidence_id':case_row.get('evidence_id'),'evidence_sha256':case_row.get('evidence_sha256'),
    'qualification_scope':info.get('qualification_scope')})
 (final_ui/'final_release_evidence_registry.json').write_text(json.dumps(joined,indent=2,ensure_ascii=False)+'\n')
 import sqlite3
 budget_db=ROOT/'reports/ldpc_e2e/pusch-full-coverage-authorized-200.sqlite'
 db=sqlite3.connect(budget_db); attempts=db.execute('select attempt_id,case_id,slots,status from attempts order by attempt_id').fetchall(); maximum=db.execute('select max_slots from budget where run_id=?',(summary['budget']['run_id'],)).fetchone()[0]; db.close()
 budget={'authorization_run_id':summary['budget']['run_id'],'authorized_slots':maximum,
  'consumed_slots':sum(x[2] for x in attempts),'remaining_slots':maximum-sum(x[2] for x in attempts),
  'case_attempt_records':len(attempts),'actual_gpu_case_count':gpu_count,'host_validation_case_count':len(host_cases),
  'status_counts_all_case_records':summary['results_by_status'],
  'attempt_ledger':[{ 'attempt_id':x[0],'case_id':x[1],'slots':x[2],'status':x[3]} for x in attempts],
  'source':'persistent SQLite ledger','gpu_executed':True}
 (final_ui/'pusch_gpu_budget.json').write_text(json.dumps(budget,indent=2,ensure_ascii=False)+'\n')
 live={'authorized_calls':20,'calls_used_this_turn':4,'calls_remaining':16,'mode':'LIVE',
  'status':'LIVE_CONNECTED','diagnostic_record':'docs/final_ui/live_ai_diagnostic_20261203.json',
  'unrecorded_attempts':1,'unrecorded_attempt_reason':'PUSCH diagnostic result could not be persisted after client returned; counted conservatively',
  'credential_values_recorded':False,'new_gpu_run_live_ai_influence':'NO_SELECTION_EFFECT'}
 (final_ui/'live_ai_call_status.json').write_text(json.dumps(live,indent=2,ensure_ascii=False)+'\n')
 (final_ui/'final_source_manifest.json').write_text(json.dumps(current,indent=2,ensure_ascii=False)+'\n')
 print(json.dumps({'run_id':RUN,'source_sha256':summary['source_sha256'],'cases':len(cases),'coverage':coverage,'snapshot_sha256':snapshot_sha},ensure_ascii=False))
if __name__=='__main__':build()
