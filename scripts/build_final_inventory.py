"""Produce a conservative static inventory; source-manifest presence is not runtime import proof."""
import ast
import hashlib
import json
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/final_release'
PKG=ROOT/'src/nr_ai_qa'


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def module_for(path):
    part=path.relative_to(ROOT/'src').with_suffix('')
    if part.name=='__init__': part=part.parent
    return '.'.join(part.parts)


def classify_module(name, reachable_pusch, reachable_ldpc):
    """Separate scenario ownership from over-approximate transitive imports."""
    parts = name.split('.')
    if 'dashboard' in parts:
        return 'DASHBOARD', 'BOTH'
    if any(part.startswith('pusch') for part in parts):
        return 'PUSCH_ONLY', 'PUSCH'
    if 'ldpc' in parts or any(part.startswith('ldpc_') for part in parts) or name == 'nr_ai_qa.qa.fault_injection':
        return 'LDPC_ONLY', 'LDPC'
    if reachable_pusch and reachable_ldpc:
        return 'SHARED_FRAMEWORK', 'BOTH'
    return ('PUSCH_ONLY', 'PUSCH') if reachable_pusch else ('LDPC_ONLY', 'LDPC') if reachable_ldpc else ('TEST_SUPPORT', 'NOT_ESTABLISHED')


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    paths=sorted(PKG.rglob('*.py'));modules={module_for(p):p for p in paths};graph={};dynamic={}
    for name,p in modules.items():
        tree=ast.parse(p.read_text()); deps=set();unknown=[]
        for node in ast.walk(tree):
            if isinstance(node,ast.Import): deps.update(a.name for a in node.names if a.name.startswith('nr_ai_qa'))
            elif isinstance(node,ast.ImportFrom):
                if node.level:
                    base=name.split('.')[:-1] if p.name!='__init__.py' else name.split('.')
                    base=base[:max(0,len(base)-node.level+1)];prefix='.'.join(base+([node.module] if node.module else []))
                else: prefix=node.module or ''
                if prefix.startswith('nr_ai_qa'):
                    deps.add(prefix);deps.update(prefix+'.'+a.name for a in node.names)
            elif isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='__import__':unknown.append('dynamic __import__')
        graph[name]=sorted(x for x in deps if x in modules);dynamic[name]=unknown
    def reachable(roots):
        seen=set();stack=list(roots)
        while stack:
            x=stack.pop()
            if x in seen or x not in graph:continue
            seen.add(x);stack.extend(graph[x])
        return seen
    pusch=reachable(['nr_ai_qa.qa.runner','nr_ai_qa.qa.pusch_oracle','nr_ai_qa.adapters.pusch_adapter',
                     'nr_ai_qa.coverage.adaptive_cli','nr_ai_qa.ai.llm_client',
                     'nr_ai_qa.investigation.runner','nr_ai_qa.regression.cli'])
    ldpc=reachable(['nr_ai_qa.ldpc.cli','nr_ai_qa.ldpc.gpu_worker','nr_ai_qa.adapters.ldpc_adapter'])
    source=ROOT/'reports/ldpc_v1/e2e-final-coverage-20261130-r2/source_manifest.json'
    recorded={x['relative_path']:x['sha256'] for x in json.loads(source.read_text())['files']} if source.is_file() else {}
    tracked=set(subprocess.check_output(['git','ls-files'],cwd=ROOT,text=True).splitlines())
    rows=[]
    for name,p in modules.items():
        rel=p.relative_to(ROOT).as_posix();in_p=name in pusch;in_l=name in ldpc
        kind,scenario=classify_module(name,in_p,in_l)
        runtime='ENTRYPOINT_OBSERVED' if name=='nr_ai_qa.ldpc.gpu_worker' else 'PYTHON_IMPORT_NOT_RECORDED'
        rows.append({'relative_path':rel,'module_name':name,'scenario':scenario,
            'role':kind,'dependency_type':kind,'static_dependencies':graph[name],'dynamic_import_flags':dynamic[name],
            'statically_reachable_from':(['PUSCH'] if in_p else [])+(['LDPC'] if in_l else []),
            'source_sha256':sha(p),'recorded_gpu_source_sha256':recorded.get(rel),'matches_recorded_gpu_source':recorded.get(rel)==sha(p) if rel in recorded else None,
            'runtime_verified':runtime,'run_ids':['e2e-final-coverage-20261130-r2','e2e-final-faults-20261130-r2'] if rel in recorded else [],
            'test_entrypoints':['tests/pusch','tests/ldpc'] if in_p and in_l else ['tests/pusch'] if in_p else ['tests/ldpc','tests/ldpc_ai_qa'] if in_l else [],
            'publication_status':'REVIEW_REQUIRED' if rel not in tracked else 'TRACKED_REVIEW_REQUIRED'})
    def write(name,data):(OUT/name).write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
    write('final_source_manifest.json',{'schema_version':1,'files':rows,'static_analysis_limit':'Not a complete dynamic/native execution trace.'})
    write('scenario_code_map.json',{'PUSCH':sorted(r['module_name'] for r in rows if r['dependency_type']=='PUSCH_ONLY'),
        'LDPC':sorted(r['module_name'] for r in rows if r['dependency_type']=='LDPC_ONLY'),
        'shared':sorted(r['module_name'] for r in rows if r['dependency_type']=='SHARED_FRAMEWORK'),
        'static_reachability':{'PUSCH':sorted(pusch),'LDPC':sorted(ldpc)},
        'limitations':['Static reachability is an overapproximation and does not prove runtime import.','Native dependencies and dynamic imports require separate runtime evidence.']})
    write('runtime_source_traceability.json',{'runtime_python_modules':'NOT_RECORDED','observed_entrypoint':'nr_ai_qa.ldpc.gpu_worker',
        'source_manifests':['reports/ldpc_v1/e2e-final-coverage-20261130-r2/source_manifest.json','reports/ldpc_v1/e2e-final-faults-20261130-r2/source_manifest.json'],
        'gpu_test_collection':'reports/ldpc_e2e/gpu-pytest-collect-20261130.log','host_test_log':'reports/ldpc_v1_1/host-e2e-final-20261130-r4/host_tests.log',
        'native_runtime':'reports/ldpc_v1/e2e-final-coverage-20261130-r2/round_01/runtime_loaded.json','sdk':'EXTERNAL_SDK_NOT_DISTRIBUTED'})
    write('cleanup_plan.json',{'policy':'No destructive action without proof','files':[{'original_path':r['relative_path'],'classification':'KEEP',
        'reason':'Current code, static dependency, test support or unresolved runtime reachability; no proof of safe deletion',
        'sha256':r['source_sha256'],'replacement':None,'dependents':'see final_source_manifest.json'} for r in rows],
        'raw_reports':'ARCHIVE_PRIVATE; retain original server files','sdk':'OPTIONAL_EXTERNAL; do not distribute'})
    write('final_artifact_map.json',{'PUSCH':{'adapter':'src/nr_ai_qa/adapters/pusch_adapter.py','test':'tests/pusch',
        'run':'v22-20261127','artifact':'SERVER_ARCHIVE:reports/coverage_v2/v22-20261127/coverage_snapshot_after.json',
        'dashboard':'data/replay/final_release/snapshot.json'},
        'LDPC':{'adapter':'src/nr_ai_qa/adapters/ldpc_adapter.py','test':'tests/ldpc',
        'run':['e2e-final-coverage-20261130-r2','e2e-final-faults-20261130-r2'],
        'artifact':'reports/ldpc_e2e/verified-current-20261130-r4/coverage_matrix.json','dashboard':'data/replay/final_release/snapshot.json'}})
    replay_path=ROOT/'data/replay/final_release/snapshot.json'
    replay=json.loads(replay_path.read_text()); evidence=[]; seen=set(); duplicates=0
    for scenario,domain in replay['scenarios'].items():
        for case in domain['cases']:
            key=(scenario,case['run_id'],case['case_id'])
            if key in seen:
                duplicates+=1
                continue
            seen.add(key)
            evidence.append({'scenario':scenario,'experiment_id':'DATA_NOT_AVAILABLE','run_id':case['run_id'],
                'case_id':case['case_id'],'test_family':case.get('test_family','DATA_NOT_AVAILABLE'),
                'requirement_ids':case.get('requirement_ids',[]),
                'coverage_obligation_ids':case.get('qualified_obligations',case.get('coverage_obligation_ids',[])),
                'execution_source':case.get('execution_source','DATA_NOT_AVAILABLE'),'ai_mode':'DATA_NOT_AVAILABLE',
                'source_sha256':case.get('source_sha256','DATA_NOT_AVAILABLE'),
                'sdk_commit':case.get('sdk_commit','DATA_NOT_AVAILABLE'),'oracle_sha256':case.get('oracle_sha256','DATA_NOT_AVAILABLE'),
                'plan_sha256':case.get('plan_sha256','DATA_NOT_AVAILABLE'),'input_sha256':case.get('input_sha256','DATA_NOT_AVAILABLE'),
                'result_status':case['status'],'evidence_status':case.get('evidence_status','DATA_NOT_AVAILABLE'),
                'quality_gate':'DATA_NOT_AVAILABLE','original_artifact_path':case.get('evidence_id','DATA_NOT_AVAILABLE'),
                'public_artifact_path':'data/replay/final_release/snapshot.json',
                'artifact_sha256':case.get('evidence_sha256','DATA_NOT_AVAILABLE'),
                'qualification_scope':domain['qualification_scope']})
    write('final_evidence_registry.json',{'schema_version':1,'records':evidence,
        'duplicate_projection_rows_removed':duplicates,'warning':'Duplicate projections are not treated as new GPU executions; missing bindings remain unavailable.'})
    write('final_dashboard_snapshot.json',{'path':'data/replay/final_release/snapshot.json','sha256':sha(replay_path),
        'schema_version':replay['schema_version'],'scenario_counts':{s:len(v['cases']) for s,v in replay['scenarios'].items()}})
    print(json.dumps({'files':len(rows),'static_pusch':len(pusch),'static_ldpc':len(ldpc),'shared':len(pusch&ldpc),'deleted':0}))

if __name__=='__main__':main()
