"""Build an allowlisted offline registry from verified server evidence, never raw IQ or prompts."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from nr_ai_qa.dashboard.final_registry import validate_registry, rv_selection_summary
from nr_ai_qa.dashboard.ldpc import load_e2e, load_ldpc
from nr_ai_qa.dashboard.release_snapshot import load as load_pusch
from nr_ai_qa.ldpc.cli import source_manifest
from nr_ai_qa.regression.provenance import digest


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def verified_noise(archive, kind):
    sub = {'numeric': 'round_01/NOISE-NUMERIC', 'statistical': 'round_02/NOISE-STAT'}[kind]
    folder = archive / 'reports/investigation/v23-20261127/rounds' / sub
    if not (folder / 'result.json').is_file() or not (folder / 'evidence_manifest.json').is_file():
        return {'status': 'DATA_NOT_AVAILABLE'}
    manifest, result = read(folder / 'evidence_manifest.json'), read(folder / 'result.json')
    if (manifest.get('qualification') != 'GPU_EVIDENCE_VALID' or manifest.get('result_sha256') != sha(folder / 'result.json')
            or result.get('gpu_executed') is not True):
        return {'status': 'DATA_NOT_AVAILABLE'}
    ref = {'path': 'reports/investigation/v23-20261127/rounds/' + sub + '/result.json',
           'sha256': manifest['result_sha256'], 'scope': 'HISTORICAL_SCOPED_RESULT'}
    if kind == 'statistical':
        return {'status': 'STATISTICAL_INCONCLUSIVE', 'config': result.get('config'),
                'paired_statistics': result.get('paired_statistics'), 'reference': ref}
    frames = [{'index': f.get('index'), 'clean_mean_abs': f.get('clean_llr_mean_abs'),
               'biased_mean_abs': f.get('biased_llr_mean_abs'), 'same_iq': f.get('same_iq'),
               'clean_errors': f.get('clean', {}).get('bit_errors'), 'biased_errors': f.get('biased', {}).get('bit_errors')}
              for f in result.get('frames', [])]
    return {'status': 'CONTROLLED_INJECTION', 'config': result.get('config'), 'frames': frames, 'reference': ref}


def current_ldpc_projection(project, run_id, source_sha256):
    folder=project/'reports/ldpc_v1'/run_id
    ident=read(folder/'run_identity.json')
    if ident.get('source_sha256') != source_sha256 or digest(read(folder/'source_manifest.json')) != source_sha256:
        raise ValueError('Current LDPC source binding mismatch')
    if read(folder/'source_manifest.json') != read(folder/'source_manifest_after.json'):
        raise ValueError('Current LDPC source changed during run')
    if read(folder/'core_runtime_qualification.json').get('status') != 'CORE_RUNTIME_QUALIFIED':
        raise ValueError('Current LDPC core runtime not qualified')
    plans=[read(p) for p in sorted(folder.glob('round_[0-9][0-9]_plan.json'))]
    if not plans or any(p.get('plan_sha256') != digest({k:v for k,v in p.items() if k!='plan_sha256'}) or p.get('identity') != ident for p in plans):
        raise ValueError('Current LDPC frozen plan mismatch')
    planned={c['case_id']:(c,p['plan_sha256']) for p in plans for c in p['cases']}
    results=read(folder/'gpu_results.json'); rows=[]; evidence={}
    if [r['case_id'] for r in results] != [c['case_id'] for p in plans for c in p['cases']] or len(planned)!=len(results):
        raise ValueError('Current LDPC actual cases do not match plan')
    for rec in results:
        path=(project/rec['evidence_id']).resolve()
        if (not path.is_relative_to(folder.resolve()) or not path.is_file() or sha(path)!=rec['evidence_sha256']
                or read(path)!=rec['result'] or rec.get('record_valid') is not True
                or rec['plan_sha256']!=planned[rec['case_id']][1] or rec['input_sha256']!=planned[rec['case_id']][0]['input_sha256']):
            raise ValueError('Current LDPC case evidence binding invalid')
        result=rec['result']; param=result['test_parameters']; expected=result.get('expected_result') or {}
        actual=result.get('actual_result') or {}; geo=expected.get('geometry') or {}
        if actual.get('gpu_execution_started') is not True or digest(param)!=rec['input_sha256']:
            raise ValueError('Current LDPC execution/input mismatch')
        if rec['qualification']['status']=='EXPECTED_DETECTION':
            array=(folder/f"round_{rec['round']:02d}"/actual.get('array_evidence','')).resolve()
            fault=rec['qualification'].get('fault') or {}
            if (fault.get('detected') is not True or not array.is_relative_to(folder.resolve()) or
                    not array.is_file() or sha(array)!=rec.get('array_sha256')):
                raise ValueError('LDPC controlled fault evidence invalid')
        for oid in rec['qualification'].get('qualified_obligations',[]): evidence.setdefault(oid,[]).append(rec['evidence_id'])
        rows.append({'scenario':'LDPC','run_id':run_id,'case_id':rec['case_id'],
            'test_family':param.get('test_type'),'status':rec['qualification']['status'],
            'execution_source':'REAL_GPU','evidence_status':'QUALIFIED_RECORD',
            'evidence_id':rec['evidence_id'],'evidence_sha256':rec['evidence_sha256'],
            'plan_sha256':rec['plan_sha256'],'input_sha256':rec['input_sha256'],
            'source_sha256':ident['source_sha256'],'oracle_sha256':ident['oracle_sha256'],
            'sdk_commit':ident['sdk_commit'],'policy_sha256':ident['policy_sha256'],
            'coverage_model_sha256':ident['model_sha256'],'requirement_ids':param.get('requirement_ids',[]),
            'oracle_checks':actual.get('checks',{}),'parameters':{k:param.get(k) for k in ('code_rate','mcs','channel_type','seed','samples','num_prbs','data_re_per_prb')},
            'tb_size':param.get('tb_size'),'rv':param.get('rv'),'bg':geo.get('bg'),
            'cb_count':geo.get('count'),'z':geo.get('z'),'k':geo.get('k'),'g':expected.get('G'),
            'bit_errors':actual.get('bit_errors'),'crc':actual.get('tb_crc'),
            'qualified_obligations':rec['qualification'].get('qualified_obligations',[])})
    obligations=read(folder/'coverage_obligations.json')
    projected=[{'obligation_id':o['obligation_id'],'requirement_id':o.get('requirement_id'),
        'category':o['category'],'required_checks':o.get('required_checks',[]),'predicate':o.get('predicate'),
        'evidence_ids':evidence.get(o['obligation_id'],[])} for o in obligations]
    summary=read(folder/'workflow_summary.json')['coverage']
    coverage={k:{'qualified':v['verified_count'],'target':v['target_count']} for k,v in summary.items()}
    for category, counts in coverage.items():
        observed=[o for o in projected if o['category']==category]
        if len(observed)!=counts['target'] or sum(bool(o['evidence_ids']) for o in observed)!=counts['qualified']:
            raise ValueError('Current LDPC coverage denominator/evidence mismatch')
    return rows,projected,coverage,ident


def current_pusch_projection(project, run_id, source_sha256):
    folder=project/'reports/ldpc_e2e'/run_id
    summary=read(folder/'summary.json'); plan=read(folder/'frozen_plan.json')
    if (summary.get('returncode') != 0 or summary.get('source_unchanged') is not True or
            summary.get('source_sha256') != source_sha256 or
            digest(read(folder/'source_manifest.json')) != source_sha256 or
            read(folder/'source_manifest.json') != read(folder/'source_manifest_after.json') or
            plan.get('plan_sha256') != digest({k:v for k,v in plan.items() if k!='plan_sha256'}) or
            summary.get('plan_sha256') != plan['plan_sha256']):
        raise ValueError('Current PUSCH plan/source binding invalid')
    import xml.etree.ElementTree as ET
    suite=ET.parse(folder/'junit.xml').getroot()
    nodes=list(suite.iter('testcase'))
    if len(nodes)!=len(plan['cases']) or any(list(n) for n in nodes):
        raise ValueError('Current PUSCH pytest batch did not complete successfully')
    rows=[]; unavailable=[]
    for case in plan['cases']:
        matches=list((folder/'pytest_tmp').rglob(case['profile_id']+'.json'))
        if len(matches)!=1:
            unavailable.append({'case_id':case['case_id'],'node':case['node'],
                'pytest_result':'PASS','evidence_status':'DATA_NOT_AVAILABLE'})
            continue
        path=matches[0]; result=read(path); actual=result.get('actual_result') or {}
        if (result.get('case_id')!=case['profile_id'] or result.get('status')!='PASS' or
                actual.get('gpu_execution_started') is not True or
                digest(result.get('test_parameters'))!=case['input_sha256']):
            raise ValueError('Current PUSCH evidence/input mismatch')
        rows.append({'scenario':'PUSCH','run_id':run_id,'case_id':case['profile_id'],
            'status':'PASS','execution_source':'REAL_GPU','evidence_status':'NOT_EVALUATED_FOR_PYTEST',
            'evidence_id':str(path.relative_to(project)),'evidence_sha256':sha(path),
            'source_sha256':source_sha256,'sdk_commit':plan['identity']['sdk_commit'],
            'oracle_sha256':plan['identity']['oracle_sha256'],'plan_sha256':plan['plan_sha256'],
            'input_sha256':case['input_sha256'],'requirement_ids':result.get('requirement_ids',[]),
            'qualification_scope':'GPU_OBSERVED_CORE_POLICY_NOT_EVALUATED'})
    return rows,unavailable,summary


def qualified_pusch_projection(project,run_id,source_sha256):
    from nr_ai_qa.regression.case_qualification import qualify_case
    from nr_ai_qa.regression.execution_plan import validate_plan
    folder=project/'reports/regression_v2'/run_id
    projected=project/'reports/coverage_v2'/(run_id+'-projection')
    summary=read(folder/'qualification_summary.json');plan=read(folder/'execution_plan.json')
    validate_plan(plan)
    core=read(folder/'core_runtime_qualification.json')
    model=read(projected/'coverage_projection.json')
    if (summary.get('execution_status')!='EXECUTED' or summary.get('ldpc_source_sha256')!=source_sha256 or
            not summary.get('source_unchanged') or core.get('status')!='CORE_RUNTIME_QUALIFIED' or
            read(folder/'ldpc_source_manifest.json')!=read(folder/'ldpc_source_manifest_after.json') or
            digest(read(folder/'ldpc_source_manifest.json'))!=source_sha256 or
            model.get('source_sha256')!=source_sha256 or model.get('plan_sha256')!=plan['plan_sha256']):
        raise ValueError('PUSCH qualified batch identity mismatch')
    gpu=read(folder/'pusch_gpu_results.json');entries={x['case_id']:x for x in plan['entries']}
    if [x['case_id'] for x in gpu['records']]!=[x['case_id'] for x in plan['entries']]:
        raise ValueError('PUSCH execution differs from frozen plan')
    mappings={x['case_id']:x for x in model['mapping']};rows=[]
    for result in gpu['records']:
        entry=entries[result['case_id']];q=qualify_case(result,entry['input'],project=project)
        evidence=(project/result['evidence_path']).resolve();mapping=mappings[result['case_id']]
        if (not q['qualified'] or not set(entry['required_oracles'])<=set(q['observed_oracles']) or
                not evidence.is_relative_to((project/'reports/ai').resolve()) or sha(evidence)!=mapping['original_sha256'] or
                mapping['input_sha256']!=entry['input_sha256']):
            raise ValueError('PUSCH case evidence invalid')
        case=entry['input']; rows.append({'scenario':'PUSCH','run_id':run_id,'case_id':result['case_id'],
            'status':result['status'],'execution_source':'REAL_GPU','evidence_status':'QUALIFIED_RECORD',
            'evidence_id':result['evidence_path'],'evidence_sha256':sha(evidence),
            'source_sha256':source_sha256,'sdk_commit':result['SDK_commit'],
            'oracle_sha256':sha(project/'src/nr_ai_qa/qa/pusch_oracle.py'),
            'policy_sha256':core['policy_sha256'],'coverage_model_sha256':model['model_sha256'],
            'plan_sha256':plan['plan_sha256'],'input_sha256':entry['input_sha256'],
            'requirement_ids':entry['requirement_ids'],'test_family':case['test_type'],
            'parameters':{k:case.get(k) for k in ('mcs','num_prbs','num_rx_ant','tb_size','snr_db','seed')},
            'oracle_checks':{k:True for k in q['observed_oracles']},
            'qualified_obligations':[a['obligation_id'] for a in model['audits'] if a['case_id']==result['case_id'] and a['status']=='VERIFIED_PASS']})
    by_case={r['case_id']:r for r in rows};evidence={}
    for audit in model['audits']:
        if audit['status']=='VERIFIED_PASS' and audit['record_valid'] and audit['case_id'] in by_case:
            evidence.setdefault(audit['obligation_id'],[]).append(by_case[audit['case_id']]['evidence_id'])
    obligations=[]
    for item in read(projected/'obligations.json'):
        condition=item.get('target_condition',{})
        values=condition
        if item['coverage_type'] in {'PAIRWISE','THREE_WAY'}:
            factors=condition.get('factors',[]);levels=condition.get('values',[])
            values=dict(zip(factors,levels)) if len(factors)==len(levels) and factors else {}
        obligations.append({'obligation_id':item['obligation_id'],'requirement_id':item['requirement_id'],
            'category':item['coverage_type'],'clause':item.get('clause'),'status':item.get('status'),
            'predicate':{'values':values},
            'required_checks':item.get('required_oracle_checks',[]),'evidence_ids':evidence.get(item['obligation_id'],[])})
    from nr_ai_qa.dashboard.scientific_models import coverage_counts
    return rows,obligations,coverage_counts(obligations),summary,model


def build(project, archive, current_runs=None, current_pusch_run=None, qualified_pusch_run=None):
    project, archive = Path(project).resolve(), Path(archive).resolve()
    pusch = load_pusch(project / 'data/replay/current')
    ldpc = load_e2e(project / 'data/replay/ldpc_e2e')
    ldpc_history = load_ldpc(project / 'data/replay/ldpc')
    original = archive / pusch['source_mapping']['coverage']['path']
    if not original.is_file() or sha(original) != pusch['source_mapping']['coverage']['sha256']:
        raise ValueError('Historical PUSCH coverage source does not match public snapshot')
    coverage_source = read(original)
    if coverage_source.get('categories') != pusch['coverage']['categories']:
        raise ValueError('PUSCH coverage projection mismatch')
    qpath = archive / 'reports/coverage_v2/v22-20261127/evidence_qualification.json'
    opath = archive / 'reports/coverage_v2/v22-20261127/obligations.json'
    if not qpath.is_file() or not opath.is_file():
        raise ValueError('PUSCH obligation or qualification source unavailable')
    quals, obligations = read(qpath), read(opath)
    if not isinstance(quals, list) or not isinstance(obligations, dict):
        raise ValueError('Invalid PUSCH source schema')
    audit = {x['obligation_id']: x for x in quals if x.get('record_valid') is True}
    history_path = archive / 'reports/coverage_v2/v22-20261127/historical_requalification.json'
    history = read(history_path)
    historically_qualified = {x['obligation_id'] for x in history
                              if x.get('record_valid') is True and x.get('obligation_qualified') is True}
    historically_qualified.update(x['obligation_id'] for x in quals
                                   if x.get('record_valid') is True and x.get('status') == 'VERIFIED_PASS')
    claimed = {oid for oid, state in coverage_source['status_by_obligation'].items() if state == 'VERIFIED_PASS'}
    if not claimed <= historically_qualified:
        raise ValueError('PUSCH coverage has obligations without recorded qualification')
    p_obligations = []
    for oid, row in sorted(obligations.items()):
        p_obligations.append({'obligation_id': oid, 'requirement_id': row.get('requirement_id'),
            'category': row.get('coverage_type'), 'clause': row.get('clause'),
            'source_category': row.get('category'), 'status': pusch['coverage']['obligation_states'].get(oid, 'DATA_NOT_AVAILABLE'),
            'case_id': audit.get(oid, {}).get('case_id', 'DATA_NOT_AVAILABLE')})
    pcoverage = {k: {'qualified': v['verified_pass_count'], 'target': v['target_count']} for k, v in coverage_source['categories'].items()}
    pcandidate_path = archive / 'reports/coverage_v2/v22-20261127/candidate_pool.json'
    pplan_path = archive / 'reports/coverage_v2/v22-20261127/execution_plan.json'
    pcandidates, pplan = read(pcandidate_path), read(pplan_path)
    pplanned = {cid for rnd in pplan.get('rounds', []) for cid in rnd.get('planned_candidate_ids', [])}
    pexecuted = {cid for rnd in pplan.get('rounds', []) for cid in rnd.get('executed_case_ids', [])}
    pai_path = archive / 'reports/coverage_v2/v22-20261127/ai_live.json'
    pai = read(pai_path)
    p_live_calls = []
    for name in ('ai_live_attempt_01.json','ai_live_attempt_02.json'):
        source = archive / 'reports/coverage_v2/v22-20261127' / name
        for call in read(source).get('calls',[]):
            p_live_calls.append({k:(call.get(k) if call.get(k) is not None else 'NOT_RECORDED') for k in
                ('mode','model_id','request_id','tokens','structure_validation','request_sha256','response_sha256')})
    replay_path = archive / 'reports/coverage_v2/v22-20261127/ai_replay.json'
    p_replay = read(replay_path)
    pai_advice = [{'candidate_id':r.get('candidate_id'),'requirement_ids':r.get('requirement_ids',[]),
                   'target_obligation_ids':r.get('target_obligation_ids',[]),
                   'validation':'ACCEPTED','gpu_executed':r.get('candidate_id') in pexecuted}
                  for r in pai.get('accepted',[])]
    pcases, p_unverified = [], []
    for r in pusch['cases']:
        if not str(r.get('case_id', '')).startswith('P'):
            continue
        status = r.get('original_status') or r.get('status')
        if status not in {'PASS', 'FAIL', 'WARN', 'EXPECTED_DETECTION', 'INCONCLUSIVE', 'KNOWN_COMPONENT_DISCREPANCY', 'BLOCKED'}:
            status = 'DATA_NOT_AVAILABLE'
        p_unverified.append({'scenario': 'PUSCH', 'run_id': r['source_run_id'], 'case_id': r['case_id'],
                       'status': status, 'execution_source': r.get('source', 'DATA_NOT_AVAILABLE'),
                       'evidence_id': 'DATA_NOT_AVAILABLE', 'evidence_sha256': 'DATA_NOT_AVAILABLE',
                       'evidence_status': 'DATA_NOT_AVAILABLE'})
    presult_path = archive / 'reports/coverage_v2/v22-20261127/execution_results.json'
    presults = read(presult_path)
    pqualified = {x['case_id'] for x in quals if x.get('record_valid') is True and x.get('status') == 'VERIFIED_PASS'}
    for recommendation in pai_advice:
        recommendation['evidence_qualified'] = recommendation['candidate_id'] in pqualified
    for r in presults:
        folder = (archive / 'reports/coverage_v2/v22-20261127').resolve()
        evidence = (folder / r['evidence_path']).resolve()
        if (not evidence.is_relative_to(folder) or not evidence.is_file() or read(evidence) != r or
                r['case_id'] not in pqualified or r.get('status') != 'PASS' or
                r.get('actual_result', {}).get('gpu_execution_started') is not True):
            raise ValueError('Historical PUSCH GPU evidence binding is incomplete')
        pcases.append({'scenario':'PUSCH', 'run_id':'v22-20261127', 'case_id':r['case_id'], 'status':'PASS',
                       'execution_source':'REAL_GPU', 'evidence_status':'HISTORICAL_SCOPED_RESULT',
                       'evidence_id':str(evidence.relative_to(archive)), 'evidence_sha256':sha(evidence),
                       'sdk_commit':r.get('SDK_commit','DATA_NOT_AVAILABLE'),
                       'input_sha256':r.get('v2_binding',{}).get('input_sha256','DATA_NOT_AVAILABLE'),
                       'coverage_obligation_ids':r.get('v2_binding',{}).get('obligation_ids',[]),
                       'requirement_ids':r.get('requirement_ids',[])})
    runs = ['e2e-final-coverage-20261130-r2', 'e2e-final-faults-20261130-r2']
    rows = []
    rv_contract = None
    qualified_evidence = {}
    for run in runs:
        folder = project / 'reports/ldpc_v1' / run
        ident = read(folder / 'run_identity.json')
        if ident.get('source_sha256') != ldpc['provenance']['source_sha256'] or read(folder / 'core_runtime_qualification.json').get('status') != 'CORE_RUNTIME_QUALIFIED':
            raise ValueError('LDPC source or runtime qualification mismatch')
        for record in read(folder / 'gpu_results.json'):
            evidence = (project / record['evidence_id']).resolve()
            if not evidence.is_relative_to(folder.resolve()) or not evidence.is_file() or sha(evidence) != record['evidence_sha256']:
                raise ValueError('LDPC evidence hash mismatch')
            if not record.get('record_valid') or read(evidence) != record['result']:
                raise ValueError('LDPC evidence invalid')
            result = record['result']; param = result['test_parameters']; expected = result.get('expected_result') or {}; actual = result.get('actual_result') or {}; geo = expected.get('geometry') or {}
            if actual.get('gpu_execution_started') is not True:
                raise ValueError('LDPC result lacks real GPU execution flag')
            if record['case_id'] == 'GENERATED-GOLD-QPSK-RV1':
                rv_contract = rv_selection_summary(param, expected, actual)
                rv_contract.update(classification='STANDALONE_RECOVERY_NOT_GUARANTEED',
                    original_status=result.get('status'), original_evidence_sha256=record['evidence_sha256'],
                    evidence_id=record['evidence_id'], raw_result_retained=True)
            for obligation_id in record['qualification'].get('qualified_obligations', []):
                qualified_evidence.setdefault(obligation_id, []).append(record['evidence_id'])
            probe = record.get('probe') or {}
            rows.append({'scenario': 'LDPC', 'run_id': run, 'case_id': record['case_id'],
                'test_family': param.get('test_type'), 'status': record['qualification']['status'],
                'execution_source': 'REAL_GPU', 'evidence_status': 'QUALIFIED_RECORD',
                'evidence_id': record['evidence_id'], 'evidence_sha256': record['evidence_sha256'],
                'plan_sha256': record['plan_sha256'], 'input_sha256': record['input_sha256'],
                'source_sha256':ident['source_sha256'], 'oracle_sha256':ident['oracle_sha256'], 'sdk_commit':ident['sdk_commit'],
                'policy_sha256': ident.get('policy_sha256', 'DATA_NOT_AVAILABLE'),
                'coverage_model_sha256': ident.get('model_sha256', 'DATA_NOT_AVAILABLE'),
                'requirement_ids': param.get('requirement_ids', []), 'oracle_checks': actual.get('checks', {}),
                'parameters': {k:param.get(k) for k in ('code_rate','mcs','channel_type','seed','samples','num_prbs','data_re_per_prb')},
                'tb_size': param.get('tb_size'), 'rv': param.get('rv'), 'bg': geo.get('bg'),
                'cb_count': geo.get('count'), 'z': geo.get('z'), 'k': geo.get('k'),
                'g': expected.get('G'), 'bit_errors': actual.get('bit_errors'), 'crc': actual.get('tb_crc'),
                'native_bg': actual.get('native_bg'), 'helper_bg': actual.get('sdk_helper_bg'),
                'helper_k': probe.get('sdk_helper_k'),
                'qualified_obligations': record['qualification'].get('qualified_obligations', [])})
    indexed = {(x['run_id'], x['case_id']): x['evidence_sha256'] for x in ldpc['gpu_cases']}
    if len(rows) != 34 or any(indexed.get((x['run_id'], x['case_id'])) != x['evidence_sha256'] for x in rows):
        raise ValueError('Public LDPC case projection differs from original evidence')
    if rv_contract is None:
        raise ValueError('Recorded RV contract evidence missing')
    risk_path = project / 'reports/ldpc_v1' / runs[0] / 'ai_risk_requests.json'
    risk = read(risk_path)
    live_ref = risk.get('reuse_provenance', {})
    live_path = project / live_ref.get('source', '')
    if (risk.get('mode') != 'LIVE' or risk.get('live_calls') != 0 or
            not live_path.is_file() or sha(live_path) != live_ref.get('source_sha256')):
        raise ValueError('Reused live recommendation provenance invalid')
    plan1 = read(project / 'reports/ldpc_v1' / runs[0] / 'round_01_plan.json')
    plan_inputs = {x['case_id']:x['input'] for x in plan1['cases']}
    ai_decisions = []
    for proposal in risk.get('accepted_recommendations', []):
        cid=proposal.get('candidate_id')
        executed=next((r for r in rows if r['case_id']==cid and r['run_id']==runs[0]),None)
        if cid not in plan_inputs or executed is None:
            continue
        control_input = plan_inputs.get('GENERATED-GOLD-QPSK-RV0') if cid == 'GENERATED-GOLD-QPSK-RV1' else None
        proposed = plan_inputs[cid]
        keys = ('tb_size','mcs','code_rate','rv','num_prbs','data_re_per_prb','seed')
        diff = {k:{'original':control_input.get(k),'proposed':proposed.get(k)} for k in keys
                if control_input is not None and control_input.get(k) != proposed.get(k)}
        ai_decisions.append({'candidate_id':cid, 'mode':'LIVE', 'live_call_in_this_run':False,
            'source':'PRIOR_LIVE_RESPONSE_REUSED', 'source_sha256':live_ref['source_sha256'],
            'requirement_ids':proposal.get('requirement_ids',[]), 'priority':proposal.get('priority'),
            'validation':'ACCEPTED', 'plan_sha256':executed['plan_sha256'],
            'gpu_executed':True, 'result':executed['status'], 'evidence_id':executed['evidence_id'],
            'comparison_case':'GENERATED-GOLD-QPSK-RV0' if control_input else 'DATA_NOT_AVAILABLE',
            'parameter_diff':diff, 'interpretation':'RV-dependent coverage; no single-RV recovery guarantee' if control_input else 'Component BG boundary only'})
    matrix = read(project / 'reports/ldpc_e2e/verified-current-20261130-r4/coverage_matrix.json')
    lcoverage = {k: {'qualified': v['qualified'], 'target': v['target']} for k, v in matrix.items()}
    for category in matrix.values():
        for obligation_id, evidence_ids in category['evidence_by_obligation'].items():
            if sorted(evidence_ids) != sorted(qualified_evidence.get(obligation_id, [])):
                raise ValueError('LDPC obligation evidence mapping mismatch')
    if lcoverage != ldpc['coverage']:
        raise ValueError('LDPC coverage projection mismatch')
    lobs = read(project / 'reports/ldpc_v1' / runs[0] / 'coverage_obligations.json')
    lcandidates = read(project / 'reports/ldpc_v1' / runs[0] / 'candidate_pool.json')
    ldpc_obligations = [{'obligation_id': o['obligation_id'], 'requirement_id': o.get('requirement_id'),
        'category': o['category'], 'required_checks': o.get('required_checks', []),'predicate':o.get('predicate'),
        'evidence_ids': matrix[o['category']]['evidence_by_obligation'].get(o['obligation_id'], [])}
        for o in lobs]
    runtime = read(project / 'reports/ldpc_v1' / runs[0] / 'round_01/runtime_loaded.json')
    full_results = read(project / 'reports/ldpc_v1' / runs[0] / 'gpu_results.json')
    env = full_results[1]['result']['actual_result']['environment']
    log = (project / 'reports/ldpc_v1' / runs[0] / 'round_01_container.log').read_text()
    driver_match = re.search(r'NVIDIA H20,\s*9\.0,\s*([^,\s]+)', log)
    env_public = {'gpu': env.get('GPU'), 'compute_capability': env.get('compute_capability'),
        'driver_version': driver_match.group(1) if driver_match else 'NOT_RECORDED',
        'cuda_toolkit': env.get('CUDA_version', 'NOT_RECORDED'), 'driver_api_version': env.get('driver_api', 'NOT_RECORDED'),
        'cupy_runtime_version': env.get('cupy_runtime', 'NOT_RECORDED'), 'pyaerial': env.get('pyaerial'),
        'sdk_commit': env.get('commit'), 'image_digest': env.get('image_digest'),
        'image': 'nvcr.io/nvidia/aerial/aerial-cuda-accelerated-ran:26-2-cubb',
        'python': runtime.get('python_version', 'NOT_RECORDED'), 'operating_system': 'NOT_RECORDED',
        'source_policy': ldpc['provenance']['source_policy'], 'native_libraries': [
            {'name': Path(e['path']).name, 'sha256': e['sha256']} for e in runtime.get('entries', [])
            if Path(e.get('path', '')).name.startswith(('libcuda.', 'libcudart.', 'libcuphy'))],
        'reference_run': runs[0]}
    source_now = digest(source_manifest())
    data = {'schema_version': 1, 'kind': 'SANITIZED_OFFLINE_EVIDENCE',
        'scenarios': {'PUSCH': {'qualification_scope': 'HISTORICAL_SCOPED_RESULT',
            'coverage': pcoverage, 'obligations': p_obligations, 'cases': pcases,
            'unverified_case_summaries': p_unverified,
            'candidate_stats': {'generated':len(pcandidates), 'legal':'DATA_NOT_AVAILABLE',
                                'selected':len(pplanned), 'gpu_executed':len(pexecuted),
                                'qualification_records':sum(x.get('record_valid') is True for x in quals)},
            'qualified_gpu_cases': len(pqualified), 'run_ids': sorted({x['run_id'] for x in pcases}|{'v23-20261127'}),
            'count_note': 'Qualified GPU cases count only the historical coverage batch; other run/case rows are not independent attempts.'},
         'LDPC': {'qualification_scope': 'RECORDED_SOURCE_ONLY',
            'current_source_qualification': 'CURRENT_SOURCE_MATCH' if source_now == ldpc['provenance']['source_sha256'] else 'REQUALIFICATION_REQUIRED',
            'coverage': lcoverage, 'obligations': ldpc_obligations, 'cases': rows,
            'candidate_stats': {'generated':len(lcandidates),
                'legal':sum(c.get('legality_status') in {'LEGAL_SCHEDULED_TB','LEGAL_COMPONENT_ONLY','LEGAL_CONTROLLED_FAULT'} for c in lcandidates),
                'selected':len(rows), 'gpu_executed':len(rows),
                'coverage_contributing_cases':sum(bool(r['qualified_obligations']) for r in rows)},
            'candidate_pool': [{k:c.get(k) for k in ('candidate_id','legality_status','coverage_obligations','expected_oracles')} for c in lcandidates],
            'qualified_gpu_cases': len(rows), 'run_ids': runs, 'source_sha256': ldpc['provenance']['source_sha256'],
            'requirements': [{k:r.get(k) for k in ('requirement_id','standard_version','clause','description','oracle_type')} for r in read(project / 'reports/ldpc_v1' / runs[0] / 'requirements.json')]}},
        'environment': env_public,
        'ai': {'pusch_history': [{k:v for k,v in r.items() if k != 'stage'} for r in pusch['ai'][:1]],
               'pusch_live_calls':p_live_calls,
               'pusch_advice':pai_advice,
               'pusch_rejected': [{'candidate_id':r.get('candidate_id'), 'reason':r.get('reason')} for r in pai.get('rejected',[])],
               'pusch_replay': {'mode':'RECORDED_REPLAY', 'source_sha256':sha(replay_path),
                   'accepted_candidate_ids':[r.get('candidate_id') for r in p_replay.get('accepted',[])]},
               'ldpc_mock': ldpc_history.get('ai', {'status':'DATA_NOT_AVAILABLE'}),
               'ldpc_accepted_candidates': ldpc['accepted_candidates'], 'ldpc_rejected_candidates': ldpc['rejected_candidates'],
               'ldpc_decisions': ai_decisions,
               'current_diagnostic': ldpc.get('current_live_investigation'), 'execution': 'RECORDED_REPLAY'},
        'investigations': {'rv': {'cases': [x for x in rows if x['case_id'] in {'GENERATED-GOLD-QPSK-RV0','GENERATED-GOLD-QPSK-RV1','LDPC-CLOSURE-MCS0-RV1','LDPC-CLOSURE-MCS0-RV2'}], 'conclusion': 'STANDALONE_RECOVERY_NOT_GUARANTEED', 'contract_review': rv_contract},
            'bg': {'cases': [x for x in rows if x['case_id'] in {'BG-R067','BG-R067-ABOVE'}], 'classification': 'KNOWN_COMPONENT_DISCREPANCY', 'scheduled_path_impact': 'NOT_ESTABLISHED', 'review': 'PENDING_REVIEW'},
            'noise': {'numeric': verified_noise(archive, 'numeric'), 'statistical': verified_noise(archive, 'statistical')}},
        'regression': {'ldpc': ldpc['regression'], 'quality_gates': ldpc['quality_gates'], 'recovery': ldpc['recovery'],
                       'actual_change_impact': ldpc.get('actual_change_impact'), 'pusch_runs': [r for r in pusch['runs'] if r.get('scenario')=='noise'],
                       'historical_pytest': pusch.get('historical_v242'), 'latest_pusch_pytest': '3 passed; evidence in server report'},
        'sources': {'pusch_coverage': {'path': pusch['source_mapping']['coverage']['path'], 'sha256': sha(original), 'scope': 'SERVER_ARCHIVE'},
                    'pusch_candidate_pool': {'path': str(pcandidate_path.relative_to(archive)), 'sha256':sha(pcandidate_path), 'scope':'SERVER_ARCHIVE'},
                    'pusch_execution_plan': {'path': str(pplan_path.relative_to(archive)), 'sha256':sha(pplan_path), 'scope':'SERVER_ARCHIVE'},
                    'pusch_ai_metadata': {'path':str(pai_path.relative_to(archive)), 'sha256':sha(pai_path), 'scope':'SERVER_ARCHIVE'},
                    'pusch_qualification': {'path': str(qpath.relative_to(archive)), 'sha256': sha(qpath), 'scope': 'SERVER_ARCHIVE'},
                    'pusch_historical_requalification': {'path':str(history_path.relative_to(archive)), 'sha256':sha(history_path), 'scope':'SERVER_ARCHIVE'},
                    'pusch_execution_results': {'path':str(presult_path.relative_to(archive)), 'sha256':sha(presult_path), 'scope':'SERVER_ARCHIVE'},
                    'pusch_obligations': {'path': str(opath.relative_to(archive)), 'sha256': sha(opath), 'scope': 'SERVER_ARCHIVE'},
                    'ldpc_public_snapshot': {'path': 'data/replay/ldpc_e2e/snapshot.json', 'sha256': sha(project/'data/replay/ldpc_e2e/snapshot.json'), 'scope': 'PUBLIC_REPLAY'},
                    'ldpc_gpu_results': [{'run_id':r, 'sha256':sha(project/'reports/ldpc_v1'/r/'gpu_results.json')} for r in runs],
                    'current_project_source_sha256': source_now},
        'limitations': ['Declared domains are not full NR conformance.', 'Single RV1 recoverability is inconclusive.',
            'BG component discrepancy is not a confirmed product bug.', 'Noise BLER remains statistically inconclusive.',
            'False-alarm rate is not estimable from a single clean control.', 'TDL/CDL are out of scope.',
            'Automatic interrupted GPU batch resume is not yet qualified.', 'Product change qualification is not assessed.',
            'Full current-source GPU pytest has not been run.']}
    if current_runs:
        current_rows=[];current_obligations=None;current_ident=None
        for current_run in current_runs:
            batch_rows,batch_obligations,_,batch_ident=current_ldpc_projection(project,current_run,source_now)
            if current_ident and any(batch_ident[k]!=current_ident[k] for k in ('source_sha256','oracle_sha256','model_sha256','policy_sha256','sdk_commit')):
                raise ValueError('Current LDPC runs use different qualification contracts')
            if current_obligations is None:
                current_obligations=batch_obligations;current_ident=batch_ident
            else:
                by_id={o['obligation_id']:o for o in current_obligations}
                if set(by_id)!={o['obligation_id'] for o in batch_obligations}:
                    raise ValueError('Current LDPC obligation registries differ')
                for o in batch_obligations:
                    existing=by_id[o['obligation_id']]
                    if (existing['category'],existing['requirement_id'],existing['required_checks'],existing['predicate']) != (o['category'],o['requirement_id'],o['required_checks'],o['predicate']):
                        raise ValueError('Current LDPC obligation definitions differ')
                    existing['evidence_ids']=sorted(set(existing['evidence_ids'])|set(o['evidence_ids']))
            current_rows.extend(batch_rows)
        if len({r['case_id'] for r in current_rows})!=len(current_rows):
            raise ValueError('Current LDPC runs contain duplicate case IDs')
        current_coverage={}
        for o in current_obligations:
            group=current_coverage.setdefault(o['category'],{'qualified':0,'target':0})
            group['target']+=1;group['qualified']+=bool(o['evidence_ids'])
        view=data['scenarios']['LDPC']
        view.update(historical_coverage=view['coverage'], historical_run_ids=view['run_ids'],
            historical_cases=view['cases'],historical_obligations=view['obligations'],
            historical_source_sha256=view['source_sha256'], coverage=current_coverage,
            obligations=current_obligations,cases=current_rows,run_ids=current_runs,
            source_sha256=current_ident['source_sha256'],qualification_scope='CURRENT_SOURCE_SCOPED_RESULT',
            current_source_qualification='CURRENT_SOURCE_MATCH',qualified_gpu_cases=len(current_rows))
        view['candidate_stats']={'gpu_executed':len(current_rows),
            'coverage_contributing_cases':sum(bool(r['qualified_obligations']) for r in current_rows)}
        data['sources']['current_ldpc_results']=[{'run_id':r,'sha256':sha(project/'reports/ldpc_v1'/r/'gpu_results.json')} for r in current_runs]
        data['sources']['current_ldpc_requirements']={'sha256':sha(project/'reports/ldpc_v1'/current_runs[0]/'requirements.json')}
    if current_pusch_run:
        current_cases,unavailable,p_summary=current_pusch_projection(project,current_pusch_run,source_now)
        view=data['scenarios']['PUSCH']
        view.update(historical_coverage=view['coverage'],historical_obligations=view['obligations'],historical_cases=view['cases'],
            historical_qualified_gpu_cases=view['qualified_gpu_cases'],historical_run_ids=view['run_ids'],
            coverage={},obligations=[],cases=current_cases,run_ids=[current_pusch_run],
            source_sha256=source_now,qualification_scope='GPU_OBSERVED_CORE_POLICY_NOT_EVALUATED',
            qualified_gpu_cases=0,pytest_nodes_without_case_evidence=unavailable,
            current_pytest={'run_id':current_pusch_run,'nodes':3,'passed':3,
                            'core_runtime_qualification':p_summary['core_runtime_qualification']})
        data['sources']['current_pusch_junit']={'run_id':current_pusch_run,
            'sha256':sha(project/'reports/ldpc_e2e'/current_pusch_run/'junit.xml')}
        data['sources']['current_pusch_requirements']={'sha256':sha(project/'specs/pusch_requirements.yaml')}
    if qualified_pusch_run:
        if current_pusch_run:raise ValueError('Choose one PUSCH execution scope')
        current_cases,current_obligations,current_coverage,p_summary,p_model=qualified_pusch_projection(project,qualified_pusch_run,source_now)
        view=data['scenarios']['PUSCH']
        view.update(historical_coverage=view['coverage'],historical_obligations=view['obligations'],historical_cases=view['cases'],
            historical_qualified_gpu_cases=view['qualified_gpu_cases'],historical_run_ids=view['run_ids'],
            coverage=current_coverage,obligations=current_obligations,cases=current_cases,run_ids=[qualified_pusch_run],
            source_sha256=source_now,qualification_scope='CURRENT_SOURCE_SCOPED_RESULT',
            qualified_gpu_cases=len(current_cases),current_source_qualification='CURRENT_SOURCE_MATCH',
            requirements=[{'requirement_id':r['requirement_id'],'standard_version':r.get('specification','')+' '+r.get('version',''),
                'clause':r.get('clause'),'description':r.get('expected_behavior'),'oracle_type':r.get('oracle_type')}
                for r in __import__('nr_ai_qa.qa.runner',fromlist=['read_yaml']).read_yaml(project/'specs/pusch_requirements.yaml')['requirements']])
        data['sources']['current_pusch_requirements']={'sha256':sha(project/'specs/pusch_requirements.yaml')}
        data['sources']['current_pusch_projection']={'run_id':qualified_pusch_run,
            'sha256':sha(project/'reports/coverage_v2'/(qualified_pusch_run+'-projection')/'coverage_projection.json')}
    if current_runs and qualified_pusch_run:
        from nr_ai_qa.regression.outcomes import current_gate
        outcomes=[]
        for record in data['scenarios']['PUSCH']['cases']+data['scenarios']['LDPC']['cases']:
            status=record['status']
            if status=='EXPECTED_DETECTION':
                outcomes.append({'status':status,'registered_injection':record['test_family'] in {'fault','noise_fault','dmrs_fault'},
                    'oracle_qualified':True,'evidence_qualified':record['evidence_status']=='QUALIFIED_RECORD'})
            else:outcomes.append(status)
        data['regression']['current_gates']={'current':current_gate(outcomes),
            'differential':'NO_BASELINE','change_qualification':'NOT_ASSESSED',
            'scope':'Registered current PUSCH profiles and LDPC declared coverage batches only; not full product conformance',
            'reason':'A standalone RV observation is inconclusive; no comparable baseline or verified product change.'}
    return validate_registry(data)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--project', type=Path, default=Path(__file__).resolve().parents[1]);parser.add_argument('--archive', type=Path, required=True);parser.add_argument('--output', type=Path);parser.add_argument('--report-dir',type=Path);parser.add_argument('--current-ldpc-run',action='append');parser.add_argument('--current-pusch-run');parser.add_argument('--qualified-pusch-run')
    args=parser.parse_args(); output=args.output or args.project/'data/replay/final_release'; output.mkdir(parents=True, exist_ok=True)
    data=build(args.project,args.archive,args.current_ldpc_run,args.current_pusch_run,args.qualified_pusch_run); raw=(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
    (output/'snapshot.json').write_bytes(raw);(output/'snapshot.sha256').write_text(hashlib.sha256(raw).hexdigest()+'\n')
    report_dir=args.report_dir or args.project/'docs/dashboard_redesign'; report_dir.mkdir(parents=True, exist_ok=True)
    scenario_records=data['scenarios']
    records=[]
    for scenario, info in scenario_records.items():
        for case in info['cases']:
            records.append({**case, 'actual_execution':True,
                'case_revision':'NOT_RECORDED',
                'qualification_scope':info['qualification_scope'],
                'release_source_sha256':data['sources']['current_project_source_sha256'],
                'source_sha256':case.get('source_sha256','DATA_NOT_AVAILABLE'),
                'oracle_sha256':case.get('oracle_sha256','DATA_NOT_AVAILABLE'),
                'policy_sha256':case.get('policy_sha256','DATA_NOT_AVAILABLE'),
                'coverage_model_sha256':case.get('coverage_model_sha256','DATA_NOT_AVAILABLE'),
                'requirement_registry_sha256':data['sources'].get('current_'+scenario.lower()+'_requirements',{}).get('sha256','DATA_NOT_AVAILABLE'),
                'frozen_plan_sha256':case.get('plan_sha256','DATA_NOT_AVAILABLE'),
                'oracle_status':'SEE_RECORDED_CHECKS' if case.get('oracle_checks') else 'DATA_NOT_AVAILABLE',
                'coverage_obligations':case.get('qualified_obligations',case.get('coverage_obligation_ids',[]))})
    manifests={
        'final_test_suite_manifest.json':{'dataset':'FINAL_CURATED_TEST_DATASET',
            'status':'CURRENT_SCOPED_CASES_QUALIFIED' if args.qualified_pusch_run and args.current_ldpc_run else 'PARTIAL_CURRENT_SOURCE_EVIDENCE',
            'note':'Current cases share the source; history and uncovered obligations remain separate.',
            'release_source_sha256':data['sources']['current_project_source_sha256'], 'cases':records},
        'final_requirement_mapping.json':{n:s['obligations'] for n,s in scenario_records.items()},
        'final_coverage_matrix.json':{n:{'scope':s['qualification_scope'],'coverage':s['coverage']} for n,s in scenario_records.items()},
        'final_execution_results.json':records,
        'final_ai_decisions.json':data['ai'],
        'final_investigations.json':data['investigations'],
        'final_quality_gates.json':{'current_run':data['regression'].get('current_gates',{'current':'NOT_ASSESSED',
            'differential':'NO_BASELINE','change_qualification':'NOT_ASSESSED'}),
            'historical':data['regression']},
        'final_dashboard_snapshot.json':data,
    }
    published={}
    for name, obj in manifests.items():
        path=report_dir/name
        path.write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
        published[name]=sha(path)
    (report_dir/'final_publication_manifest.json').write_text(json.dumps({
        'snapshot_sha256':hashlib.sha256(raw).hexdigest(), 'artifacts':published,
        'raw_arrays_included':False, 'source_qualification':'SCOPED_CORE_QUALIFIED' if args.qualified_pusch_run else 'PUSCH_NOT_EVALUATED'},indent=2)+'\n')
    print(json.dumps({'output':str(output),'sha256':hashlib.sha256(raw).hexdigest(),'pusch_cases':len(data['scenarios']['PUSCH']['cases']),'ldpc_cases':len(data['scenarios']['LDPC']['cases'])}))

if __name__ == '__main__': main()
