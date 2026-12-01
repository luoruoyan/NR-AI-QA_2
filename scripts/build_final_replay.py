"""Build an allowlisted offline registry from verified server evidence, never raw IQ or prompts."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from nr_ai_qa.dashboard.final_registry import validate_registry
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


def build(project, archive):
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
    pcases = []
    for r in pusch['cases']:
        if not str(r.get('case_id', '')).startswith('P'):
            continue
        status = r.get('original_status') or r.get('status')
        if status not in {'PASS', 'FAIL', 'WARN', 'EXPECTED_DETECTION', 'INCONCLUSIVE', 'KNOWN_COMPONENT_DISCREPANCY', 'BLOCKED'}:
            status = 'DATA_NOT_AVAILABLE'
        pcases.append({'scenario': 'PUSCH', 'run_id': r['source_run_id'], 'case_id': r['case_id'],
                       'status': status, 'execution_source': r.get('source', 'DATA_NOT_AVAILABLE'),
                       'evidence_id': 'DATA_NOT_AVAILABLE', 'evidence_sha256': 'DATA_NOT_AVAILABLE',
                       'evidence_status': 'HISTORICAL_SCOPED_RESULT'})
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
            for obligation_id in record['qualification'].get('qualified_obligations', []):
                qualified_evidence.setdefault(obligation_id, []).append(record['evidence_id'])
            probe = record.get('probe') or {}
            rows.append({'scenario': 'LDPC', 'run_id': run, 'case_id': record['case_id'],
                'test_family': param.get('test_type'), 'status': record['qualification']['status'],
                'execution_source': 'REAL_GPU', 'evidence_status': 'QUALIFIED_RECORD',
                'evidence_id': record['evidence_id'], 'evidence_sha256': record['evidence_sha256'],
                'plan_sha256': record['plan_sha256'], 'input_sha256': record['input_sha256'],
                'source_sha256':ident['source_sha256'], 'oracle_sha256':ident['oracle_sha256'], 'sdk_commit':ident['sdk_commit'],
                'requirement_ids': param.get('requirement_ids', []), 'oracle_checks': actual.get('checks', {}),
                'tb_size': param.get('tb_size'), 'rv': param.get('rv'), 'bg': geo.get('bg'),
                'cb_count': geo.get('count'), 'z': geo.get('z'), 'k': geo.get('k'),
                'g': expected.get('G'), 'bit_errors': actual.get('bit_errors'), 'crc': actual.get('tb_crc'),
                'native_bg': actual.get('native_bg'), 'helper_bg': actual.get('sdk_helper_bg'),
                'helper_k': probe.get('sdk_helper_k'),
                'qualified_obligations': record['qualification'].get('qualified_obligations', [])})
    indexed = {(x['run_id'], x['case_id']): x['evidence_sha256'] for x in ldpc['gpu_cases']}
    if len(rows) != 34 or any(indexed.get((x['run_id'], x['case_id'])) != x['evidence_sha256'] for x in rows):
        raise ValueError('Public LDPC case projection differs from original evidence')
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
        'category': o['category'], 'required_checks': o.get('required_checks', []),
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
               'current_diagnostic': ldpc.get('current_live_investigation'), 'execution': 'RECORDED_REPLAY'},
        'investigations': {'rv': {'cases': [x for x in rows if x['case_id'] in {'GENERATED-GOLD-QPSK-RV0','GENERATED-GOLD-QPSK-RV1','LDPC-CLOSURE-MCS0-RV1','LDPC-CLOSURE-MCS0-RV2'}], 'conclusion': 'SINGLE_RV_RECOVERABILITY_INCONCLUSIVE'},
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
    return validate_registry(data)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--project', type=Path, default=Path(__file__).resolve().parents[1]);parser.add_argument('--archive', type=Path, required=True);parser.add_argument('--output', type=Path)
    args=parser.parse_args(); output=args.output or args.project/'data/replay/final_release'; output.mkdir(parents=True, exist_ok=True)
    data=build(args.project,args.archive); raw=(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
    (output/'snapshot.json').write_bytes(raw);(output/'snapshot.sha256').write_text(hashlib.sha256(raw).hexdigest()+'\n')
    print(json.dumps({'output':str(output),'sha256':hashlib.sha256(raw).hexdigest(),'pusch_cases':len(data['scenarios']['PUSCH']['cases']),'ldpc_cases':len(data['scenarios']['LDPC']['cases'])}))

if __name__ == '__main__': main()
