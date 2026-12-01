"""Build and execute bounded evidence-driven LDPC plans."""
import argparse
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

from nr_ai_qa.ldpc.execution import freeze_plan, check_plan, validate_budget, validate_requested_plan, reserve_plan
from nr_ai_qa.ldpc.closure import build_closure_candidates
from nr_ai_qa.ldpc.feedback import advise, investigate
from nr_ai_qa.ldpc.model import build_model, select_batch, verify_selection
from nr_ai_qa.ldpc.qualification import qualify, verify_fault_arrays
from nr_ai_qa.qa.oracle import mcs_parameters
from nr_ai_qa.qa.runner import ROOT, PINNED_COMMIT
from nr_ai_qa.regression.core_provenance import POLICY_SHA256, qualify_core
from nr_ai_qa.regression.provenance import digest
from nr_ai_qa.regression.runtime_preflight import run_image_preflight


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n')


def atomic_checkpoint(path, value):
    """Durably replace checkpoint JSON without exposing a partially written file."""
    path = Path(path)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                         prefix='.checkpoint-', delete=False) as stream:
            temp = stream.name
            json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
        folder = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(folder)
        finally:
            os.close(folder)
    finally:
        if temp and os.path.exists(temp):
            os.unlink(temp)


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_manifest():
    files = []
    for folder in ('src/nr_ai_qa', 'configs', 'specs'):
        for path in sorted((ROOT / folder).rglob('*')):
            if path.is_file() and path.suffix in {'.py', '.yaml', '.json'} and '__pycache__' not in path.parts:
                files.append({'relative_path': path.relative_to(ROOT).as_posix(), 'sha256': file_hash(path), 'role': 'project'})
    script = ROOT / 'scripts/run_qa_container.sh'
    files.append({'relative_path': script.relative_to(ROOT).as_posix(), 'sha256': file_hash(script), 'role': 'launcher'})
    sdk = ROOT / 'sdk/aerial-cuda-accelerated-ran'
    paths = list((sdk / 'pyaerial/src/aerial/pycuphy').glob('_pycuphy*.so'))
    paths += [sdk / 'build-pyaerial-x86/cuPHY/src/cuphy/libcuphy.so',
              sdk / 'build-pyaerial-x86/cuPHY/src/cuphy/libcuphy_ldpc.so']
    paths += list((sdk / 'pyaerial/src/aerial').rglob('*.py'))
    for path in sorted(paths):
        if not path.is_file():
            raise ValueError('SDK dependency missing')
        files.append({'relative_path': 'sdk/aerial-cuda-accelerated-ran/' + path.relative_to(sdk).as_posix(),
                      'sha256': file_hash(path), 'role': 'SDK'})
    return {'schema': 'ldpc-source-v1', 'files': files}


def execution_bundle():
    bundle = build_model()
    bundle["candidates"].extend(build_closure_candidates(bundle))
    return bundle


def prioritize_candidates(prior, suggested, registered):
    """Honor validated suggestions without displacing the built-in mandatory prefix."""
    protected = [c for c in ('BG-R067', 'GOLD-QPSK', 'GOLD-BG1') if c in prior]
    options = list(dict.fromkeys(c for c in suggested if c in registered and c not in protected))
    return protected + options + [c for c in prior if c not in protected and c not in options]


def remaining_priorities(prior, completed, available):
    """Preserve feedback order without placing a candidate twice in one batch."""
    return list(dict.fromkeys(cid for cid in prior if cid not in completed and cid in available))


def verified_ai_priorities(ai, bundle):
    """Revalidate stored advice against the current local candidate registry."""
    if ai.get('status') not in {'ACCEPTED', 'PARTIALLY_ACCEPTED'}:
        return []
    from nr_ai_qa.ldpc.feedback import qualify_risk_recommendations, validate_risk, verified_historical_evidence
    context, response = ai.get('context'), ai.get('response')
    if not isinstance(context, dict) or not isinstance(response, dict) or context.get('model_sha256') != digest(bundle['model']):
        raise ValueError('AI context model mismatch')
    registered = {c['candidate_id']: c for c in bundle['candidates']}
    for item in context.get('candidates', []):
        actual = registered.get(item.get('candidate_id'))
        if actual is None or any(key not in actual or item[key] != actual[key] for key in
                                 ('requirement_ids', 'coverage_obligations', 'expected_oracles', 'estimated_cost')):
            raise ValueError('AI context candidate mismatch')
        for key in ('input_parameters', 'derived_parameters', 'legality_status'):
            if key in item and item[key] != actual.get(key):
                raise ValueError('AI context candidate input mismatch')
    if ai.get('mode') == 'LIVE':
        from nr_ai_qa.dashboard.ldpc import load_ldpc
        verified = verified_historical_evidence(load_ldpc(), ROOT)
        if set(context.get('allowed_evidence_ids', [])) != set(verified):
            raise ValueError('AI context evidence mismatch')
        if context.get('require_evidence') is not True:
            raise ValueError('Live advice must require evidence')
        accepted, _ = qualify_risk_recommendations(response, context)
    else:
        valid, _ = validate_risk(response, context)
        accepted = response.get('recommendations', []) if valid else []
    priorities = [row['candidate_id'] for row in accepted]
    if priorities != ai.get('priority_ids'):
        raise ValueError('Stored AI priorities do not match validation')
    return priorities


def run_budgeted_worker(cmd, root, env, log_path, cidfile, deadline, ledger, plan, identity):
    """Reserve a frozen batch before launching; unknown attempts retain their slots."""
    attempts = reserve_plan(ledger, plan, identity) if ledger else []
    from nr_ai_qa.ai.gpu_execution import GpuExecutor
    with Path(log_path).open('x') as stream:
        with subprocess.Popen(cmd, cwd=root, env=env, stdout=stream, stderr=subprocess.STDOUT,
                              start_new_session=True) as process:
            try:
                returncode = process.wait(timeout=max(0.1, deadline - time.monotonic()))
            except (subprocess.TimeoutExpired, KeyboardInterrupt):
                GpuExecutor._cancel(process, cidfile, stream, env)
                if ledger:
                    for attempt in attempts:
                        ledger.finish(attempt, 'UNKNOWN')
                raise
    if ledger:
        for attempt in attempts:
            ledger.finish(attempt, 'EXECUTED' if returncode == 0 else 'FAILED')
    return returncode


def assess_resume(root, plan_name, ledger):
    """Read-only formal recovery assessment; never infer that absent evidence means unexecuted."""
    from nr_ai_qa.ldpc.recovery import assess_batch_recovery
    root = Path(root).resolve()
    if not root.is_relative_to((ROOT / 'reports/ldpc_v1').resolve()):
        raise ValueError('Run directory outside allowed root')
    if not isinstance(plan_name, str) or not re.fullmatch(r'round_[0-9]{2}_plan\.json', plan_name):
        raise ValueError('Invalid frozen plan name')
    identity = json.loads((root / 'run_identity.json').read_text())
    source = json.loads((root / 'source_manifest.json').read_text())
    if (identity.get('run_id') != root.name or digest(source) != identity.get('source_sha256') or
            source_manifest() != source or identity.get('policy_sha256') != POLICY_SHA256 or
            identity.get('sdk_commit') != PINNED_COMMIT):
        raise ValueError('Recovery source, policy or run mismatch')
    sdk = subprocess.check_output(['git', '-C', str(ROOT / 'sdk/aerial-cuda-accelerated-ran'), 'rev-parse', 'HEAD'], text=True).strip()
    if sdk != identity['sdk_commit']:
        raise ValueError('Recovery SDK mismatch')
    plan = json.loads((root / plan_name).read_text())
    index = root / 'recovery_bundles.json'
    refs = {}
    if index.is_file():
        for entry in json.loads(index.read_text()):
            folder = (ROOT / entry['directory']).resolve()
            if not folder.is_relative_to(root / 'recovery') or entry['case_id'] in refs:
                raise ValueError('Invalid recovery bundle index')
            refs[entry['case_id']] = {'folder':str(folder.relative_to(root)), 'identity':entry['identity']}
    return assess_batch_recovery(root, plan, identity, ledger, refs)


def create(run_id, mode, replay=None, max_llm_calls=1):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', run_id):
        raise ValueError('Invalid run ID')
    root = ROOT / 'reports/ldpc_v1' / run_id
    root.mkdir(parents=True, exist_ok=False)
    bundle = execution_bundle()
    source = source_manifest()
    sdk = subprocess.check_output(['git', '-C', str(ROOT / 'sdk/aerial-cuda-accelerated-ran'), 'rev-parse', 'HEAD'], text=True).strip()
    if sdk != PINNED_COMMIT:
        raise ValueError('SDK commit mismatch')
    identity = {'run_id': run_id, 'source_sha256': digest(source), 'oracle_sha256': file_hash(ROOT / 'src/nr_ai_qa/qa/oracle.py'),
                'model_sha256': digest(bundle['model']), 'candidate_pool_sha256': digest(bundle['candidates']),
                'policy_sha256': POLICY_SHA256, 'sdk_commit': sdk}
    write(root / 'source_manifest.json', source)
    write(root / 'run_identity.json', identity)
    for key, filename in [('model', 'coverage_model'), ('requirements', 'requirements'), ('candidates', 'candidate_pool'),
                          ('obligations', 'coverage_obligations'), ('rejected', 'rejection_reasons'), ('infeasible', 'infeasible')]:
        write(root / (filename + '.json'), bundle[key])
    if type(max_llm_calls) is not int or not 0 <= max_llm_calls <= 10:
        raise ValueError("Invalid LLM budget")
    ai = advise(bundle, mode, replay, max_llm_calls=max_llm_calls)
    write(root / 'ai_risk_requests.json', ai)
    return root


def execute(root, max_cases, max_seconds, max_rounds, max_tb, max_llm_calls, focus=None, approved_regression=False,
            request_path=None, request_sha256=None, budget_ledger=None, synthetic_change_paths=None):
    validate_budget(max_cases, max_seconds, max_rounds, max_tb, max_llm_calls)
    root = Path(root).resolve()
    if not root.is_relative_to((ROOT / 'reports/ldpc_v1').resolve()):
        raise ValueError('Run directory outside allowed root')
    if (root / 'checkpoint.json').exists() or any(root.glob('round_[0-9][0-9]_plan.json')):
        raise ValueError('Existing execution requires evidence recovery; blind restart is forbidden')
    identity = json.loads((root / 'run_identity.json').read_text())
    source_before = json.loads((root / 'source_manifest.json').read_text())
    if source_manifest() != source_before:
        raise ValueError('Source changed before execution')
    bundle = execution_bundle()
    if digest(bundle['candidates']) != identity.get('candidate_pool_sha256'):
        raise ValueError('Candidate pool mismatch')
    if digest(bundle['model']) != identity['model_sha256']:
        raise ValueError('Model mismatch')
    ai = json.loads((root / 'ai_risk_requests.json').read_text())
    candidate_map = {c['candidate_id']: c for c in bundle['candidates']}
    ai_priority = verified_ai_priorities(ai, bundle)
    request_binding = None
    if request_path is not None:
        request_path = Path(request_path).resolve()
        if not request_path.is_relative_to((ROOT / 'reports/ldpc_v1_1').resolve()):
            raise ValueError('Request outside LDPC V1.1 reports')
        if (not request_sha256 or not re.fullmatch(r'[a-f0-9]{64}', request_sha256)
                or file_hash(request_path) != request_sha256):
            raise ValueError('Approved request hash missing or mismatch')
        if focus or approved_regression:
            raise ValueError('Request cannot be combined with focus or regression selection')
        request = json.loads(request_path.read_text())
        requested_plan = json.loads((request_path.parent / 'frozen_plan.json').read_text())
        focus = validate_requested_plan(request, requested_plan, identity, bundle,
                                        max_cases, max_seconds, max_llm_calls)
        if ai.get('live_calls', 0) > request['max_llm_calls']:
            raise ValueError('LLM budget exceeded before request execution')
        request_binding = {'request_sha256': request_sha256, 'requested_plan_sha256': requested_plan['plan_sha256']}
    elif request_sha256 is not None:
        raise ValueError('Request hash provided without request')
    approved_entries = []
    if approved_regression:
        from nr_ai_qa.ldpc.bank import load_bank, select_approved
        approved = select_approved(load_bank(), 'PHY_COMPONENT_CHANGE')
        if not approved:
            raise ValueError('No human-approved LDPC candidate')
        approved_entries = [{'regression_id': c['regression_id'], 'revision': c['regression_revision'],
                             'candidate_sha256': c['candidate_sha256'], 'review_sha256': digest(c['review']),
                             'case_id': c['test_case']['case_id']}
                            for c in approved]
        if any(x['case_id'] not in candidate_map for x in approved_entries):
            raise ValueError('Approved case is not in the legal candidate registry')
        for c in approved:
            if c['test_case'] != candidate_map[c['test_case']['case_id']]['input_parameters']:
                raise ValueError('Approved candidate input changed')
        focus = [x['case_id'] for x in approved_entries]
    if focus and (len(focus) != len(set(focus)) or set(focus) - candidate_map.keys()):
        raise ValueError('Invalid focus cases')
    regression_binding = None
    if synthetic_change_paths is not None:
        if focus or approved_regression or request_path:
            raise ValueError('Synthetic regression cannot override another selection')
        from nr_ai_qa.ldpc.bank import load_bank
        from nr_ai_qa.ldpc.regression import plan_formal_regression
        selection = plan_formal_regression(bundle, synthetic_change_paths, load_bank(), identity, max_cases)
        if selection['status'] != 'READY':
            raise ValueError(selection['status'])
        focus = selection['selected_case_ids']
        selection_path = root / 'regression_selection_plan.json'
        with selection_path.open('x') as stream:
            json.dump(selection, stream, indent=2, ensure_ascii=False)
            stream.write('\n')
        regression_binding = {'selection_sha256': file_hash(selection_path),
                              'frozen_regression_plan_sha256': selection['frozen_plan']['plan_sha256'],
                              'change_source': 'SYNTHETIC_CHANGE_SCENARIO'}
    deadline = time.monotonic() + max_seconds
    preflight = ROOT / 'reports/investigation' / ('ldpc-runtime-' + identity['run_id'])
    all_paths = json.loads((ROOT / 'configs/regression/runtime_paths.json').read_text())['paths']
    image_paths = [p for p in all_paths if re.match(r'lib(?:cuda|cudart)\.so(?:\.|$)', Path(p).name)]
    image_before = run_image_preflight(ROOT, preflight, 'before', image_paths, deadline)
    records, runtimes, envs, rounds = [], [], [], []
    completed = set()
    statistical_tb_used = 0
    targets = {x['obligation_id'] for x in bundle['obligations']}
    prior = [x for x in ['BG-R067', 'GOLD-QPSK', 'GOLD-BG1', 'SEG-BG2-TWO', 'SEG-BG1-TWO',
                          'RV-BG1-1', 'RV-BG1-2', 'RV-BG1-3', 'RV-BG2-1', 'RV-BG2-2', 'RV-BG2-3',
                          'FAULT-RM-FLIP', 'FAULT-CRC-FLIP', 'F01-TB-CRC', 'F02-CB-CRC', 'F03-RV',
                          'F04-LLR-SIGN', 'F05-LLR-ZERO', 'F06-FILLER', 'F07-CB-REORDER',
                          'F08-SCRAMBLING', 'GENERATED-GOLD-QPSK-RV1', 'GENERATED-GOLD-BG1-RV2', 'AWGN-SMOKE'] if x in {c['candidate_id'] for c in bundle['candidates']}]
    prior = prioritize_candidates(prior, ai_priority, set(candidate_map))
    if focus:
        prior = focus
    for number in range(1, max_rounds + 1):
        remaining = max_cases - len(completed)
        if remaining <= 0 or time.monotonic() >= deadline:
            break
        uncovered = targets - {oid for r in records for oid in r['qualification']['qualified_obligations']}
        available = [c for c in bundle['candidates'] if c['candidate_id'] not in completed and
                     (c['input_parameters']['test_type'] != 'awgn' or
                      c['input_parameters']['samples'] <= max_tb - statistical_tb_used) and
                     (c['candidate_id'] != 'BG-R067-ABOVE' or 'BG-R067' in completed) and
                     (not focus or c['candidate_id'] in focus)]
        required = remaining_priorities(prior, completed, {c['candidate_id'] for c in available})
        cap = min(remaining, 10)
        ids = required[:cap]
        extra = select_batch([c for c in available if c['candidate_id'] not in ids], uncovered, cap - len(ids), prior)
        ids += extra
        if not ids:
            break
        verify_selection(bundle, ids)
        cases = [candidate_map[cid]['input_parameters'] for cid in ids]
        statistical_tb_used += sum(c['samples'] for c in cases if c['test_type'] == 'awgn')
        if statistical_tb_used > max_tb:
            raise ValueError('Statistical TB budget exceeded')
        plan = freeze_plan(identity, number, cases)
        if request_binding:
            plan['request_binding'] = request_binding
            plan['plan_sha256'] = digest({k: v for k, v in plan.items() if k != 'plan_sha256'})
        if approved_entries:
            plan['approved_regression'] = approved_entries
            plan['plan_sha256'] = digest({k: v for k, v in plan.items() if k != 'plan_sha256'})
        if regression_binding:
            plan['regression_binding'] = regression_binding
            plan['plan_sha256'] = digest({k: v for k, v in plan.items() if k != 'plan_sha256'})
        plan_path = root / f'round_{number:02d}_plan.json'
        write(plan_path, plan)
        out = root / f'round_{number:02d}'
        cmd = ['scripts/run_qa_container.sh', '-m', 'nr_ai_qa.ldpc.gpu_worker', '--plan',
               plan_path.relative_to(ROOT).as_posix(), '--output', out.relative_to(ROOT).as_posix()]
        log = root / f'round_{number:02d}_container.log'
        cidfile = root / f'round_{number:02d}.cid'
        env = {key: os.environ[key] for key in ('PATH', 'HOME', 'LANG', 'LC_ALL') if key in os.environ}
        env['NRQA_CONTAINER_CIDFILE'] = str(cidfile)
        returncode = run_budgeted_worker(cmd, ROOT, env, log, cidfile, deadline, budget_ledger, plan, identity)
        if returncode != 0:
            rounds.append({'round': number, 'status': 'ENVIRONMENT_ERROR', 'returncode': returncode})
            break
        completion = json.loads((out / 'completion.json').read_text())
        results = json.loads((out / 'gpu_results.json').read_text())
        probes = json.loads((out / 'sdk_probe.json').read_text())
        runtime = json.loads((out / 'runtime_loaded.json').read_text())
        if (completion['plan_sha256'] != plan['plan_sha256'] or completion['result_sha256'] != digest(results)
                or completion['probe_sha256'] != digest(probes) or [r['case_id'] for r in results] != ids):
            raise ValueError('Batch completion mismatch')
        runtimes.append(runtime)
        for entry, result, probe in zip(plan['cases'], results, probes):
            cid = entry['case_id']
            evidence = (out / 'evidence' / (cid + '.json')).resolve()
            valid = (evidence.is_relative_to(out.resolve()) and evidence.is_file() and
                     json.loads(evidence.read_text()) == result and result['test_parameters'] == entry['input'] and
                     probe['case_id'] == cid and probe['input_sha256'] == entry['input_sha256'])
            actual = result['actual_result']
            geometry = result['expected_result'].get('geometry') or {}
            valid = valid and probe['sdk_helper_bg'] == actual.get('sdk_helper_bg')
            if cid != 'BG-R067':
                valid = valid and probe['sdk_helper_bg'] == geometry.get('bg') and probe['sdk_helper_k'] == geometry.get('k')
            if entry['input']['mcs'] is not None:
                qm, rate = mcs_parameters(entry['input']['mcs'])
                valid = valid and probe['sdk_qm'] == qm and probe['sdk_rate_numerator'] / 1024 == rate
            if entry['input']['test_type'] == 'fault' and result['status'] == 'EXPECTED_DETECTION':
                array_path = (out / result['actual_result'].get('array_evidence', '')).resolve()
                valid = valid and array_path.is_relative_to(out.resolve()) and verify_fault_arrays(entry['input'], result, array_path)
            matched = set(verify_selection(bundle, [cid]))
            qualification = qualify(entry['input'], result, [o for o in bundle['obligations'] if o['obligation_id'] in matched])
            if not valid:
                qualification.update(status='EVIDENCE_INVALID', qualified_obligations=[])
            envs.append(result['actual_result'].get('environment') or {})
            records.append({'candidate_id': cid, 'case_id': cid, 'round': number, 'input_sha256': entry['input_sha256'],
                'plan_sha256': plan['plan_sha256'], 'evidence_id': str(evidence.relative_to(ROOT)),
                'evidence_sha256': file_hash(evidence) if evidence.is_file() else None,
                'array_sha256': file_hash(array_path) if entry['input']['test_type'] == 'fault' and result['status'] == 'EXPECTED_DETECTION' and array_path.is_file() else None,
                'record_valid': valid, 'qualification': qualification, 'result': result, 'probe': probe})
            completed.add(cid)
        update = investigate(bundle, records, completed)
        prior = update['priority_ids'] + prior
        rounds.append({'round': number, 'selected': ids, 'plan_sha256': plan['plan_sha256'],
                       'actual_gpu_count': sum(r['result']['actual_result'].get('gpu_execution_started') is True for r in records),
                       'feedback': update['decisions'], 'next_priority': update['priority_ids']})
        atomic_checkpoint(root / 'checkpoint.json', {'identity': identity, 'completed': sorted(completed),
                          'rounds': rounds, 'budget': budget_ledger.snapshot() if budget_ledger else None})
    image_after = run_image_preflight(ROOT, preflight, 'after', image_paths, deadline)
    source_after = source_manifest()
    write(root / 'source_manifest_after.json', source_after)
    core = qualify_core(source_before, source_after, runtimes, image_before, image_after, envs)
    if core['status'] != 'CORE_RUNTIME_QUALIFIED':
        for record in records:
            record['record_valid'] = False
            record['qualification']['qualified_obligations'] = []
            record['qualification']['status'] = 'EVIDENCE_INVALID'
    recovery_bundles = []
    if core['status'] == 'CORE_RUNTIME_QUALIFIED':
        from nr_ai_qa.ldpc.recovery import prepare_case_bundle
        for record in records:
            result = record['result']
            if result['status'] not in {'PASS', 'EXPECTED_DETECTION'} or result['test_parameters']['test_type'] in {'bg_probe', 'awgn'}:
                continue
            round_dir = root / f"round_{record['round']:02d}"
            array_rel = result['actual_result'].get('array_evidence')
            if not array_rel:
                continue
            array_path = (round_dir / array_rel).resolve()
            if not array_path.is_relative_to(round_dir.resolve()) or not array_path.is_file():
                raise ValueError('Recovery array path invalid')
            plan = json.loads((root / f"round_{record['round']:02d}_plan.json").read_text())
            runtime = json.loads((round_dir / 'runtime_loaded.json').read_text())
            folder = root / 'recovery' / record['case_id']
            recovered_identity = prepare_case_bundle(folder, identity=identity, plan=plan,
                case=result['test_parameters'], result=result, probe=record['probe'], raw_arrays=array_path,
                container_log=root / f"round_{record['round']:02d}_container.log",
                source_before=source_before, source_after=source_after, runtime=runtime,
                image_before=image_before, image_after=image_after, returncode=0)
            recovery_bundles.append({'case_id': record['case_id'], 'directory': str(folder.relative_to(ROOT)),
                                     'identity': recovered_identity, 'state': 'PREPARED_NOT_RECOVERED'})
    write(root / 'recovery_bundles.json', recovery_bundles)
    feedback = investigate(bundle, records, completed)
    coverage = {}
    for category in sorted({x['category'] for x in bundle['obligations']}):
        obs = [x for x in bundle['obligations'] if x['category'] == category]
        verified = {oid for r in records for oid in r['qualification']['qualified_obligations']}
        exercised = {oid for r in records for oid in verify_selection(bundle, [r['candidate_id']])
                     if r['result']['actual_result'].get('gpu_execution_started') is True}
        coverage[category] = {'target_count': len(obs), 'exercised_count': sum(o['obligation_id'] in exercised for o in obs),
                              'verified_count': sum(o['obligation_id'] in verified for o in obs),
                              'gaps': [o['obligation_id'] for o in obs if o['obligation_id'] not in verified]}
    write(root / 'core_runtime_qualification.json', core)
    write(root / 'gpu_results.json', records)
    write(root / 'coverage_matrix.json', coverage)
    write(root / 'investigation.json', feedback)
    write(root / 'regression_candidates.json', feedback['regression_candidates'])
    write(root / 'workflow_summary.json', {'run_id': identity['run_id'], 'rounds': rounds,
        'gpu_cases': sum(r['result']['actual_result'].get('gpu_execution_started') is True for r in records),
        'core_status': core['status'], 'coverage': coverage, 'source_sha256': identity['source_sha256'],
        'live_api_calls': ai['live_calls'], 'remaining': max_cases - len(completed),
        'status': 'PARTIAL_COVERAGE' if any(v['gaps'] for v in coverage.values()) else 'VERIFIED'})
    return core['status']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['plan', 'execute', 'reconcile', 'resume-assess', 'review-candidate'])
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--mode', choices=['mock', 'replay', 'live'], default='mock')
    parser.add_argument('--replay')
    parser.add_argument('--recovery-case')
    parser.add_argument('--recovery-plan')
    parser.add_argument('--approved-regression', action='store_true')
    parser.add_argument('--request', help='Prepared V1.1 request; requires separately approved SHA-256')
    parser.add_argument('--request-sha256', help='SHA-256 of the exact request file approved by the user')
    parser.add_argument('--budget-ledger', help='Persistent E2E GPU slot ledger under reports/ldpc_e2e')
    parser.add_argument('--budget-run-id', help='Ledger-wide run ID shared by E2E batches')
    parser.add_argument('--synthetic-change-path', action='append', help='Registered synthetic change path for regression planning')
    parser.add_argument('--reviewer')
    parser.add_argument('--review-reason')
    parser.add_argument('--decision', choices=['APPROVED', 'REJECTED'])
    parser.add_argument('--focus', action='append', default=[])
    parser.add_argument('--max-cases', type=int, default=24)
    parser.add_argument('--max-gpu-seconds', type=int, default=900)
    parser.add_argument('--max-rounds', type=int, default=3)
    parser.add_argument('--max-tb', type=int, default=64)
    parser.add_argument('--max-llm-calls', type=int, default=4)
    args = parser.parse_args()
    if args.command == 'plan':
        print(create(args.run_id, args.mode, args.replay, args.max_llm_calls))
    elif args.command == 'review-candidate':
        from nr_ai_qa.ldpc.bank import historical_pending
        from nr_ai_qa.regression.policy import review
        from nr_ai_qa.regression.review_store import record_review
        if not args.reviewer or not args.review_reason or not args.decision:
            raise ValueError('Explicit reviewer, reason and decision are required')
        candidate = historical_pending()
        decision = review(candidate, args.reviewer, args.decision, args.review_reason, candidate['regression_revision'])
        print(record_review(ROOT / 'reports/regression_v2/reviews', decision, candidate))
    elif args.command == 'resume-assess':
        if not args.budget_ledger or not args.budget_run_id or not args.recovery_plan:
            raise ValueError('Recovery plan, existing budget ledger and budget run ID required')
        path = Path(args.budget_ledger).resolve()
        if not path.is_relative_to((ROOT / 'reports/ldpc_e2e').resolve()) or not path.is_file():
            raise ValueError('Existing E2E budget ledger required')
        from nr_ai_qa.ldpc.budget import BudgetLedger
        print(json.dumps(assess_resume(ROOT / 'reports/ldpc_v1' / args.run_id, args.recovery_plan,
                                      BudgetLedger(path, args.budget_run_id, 200))))
    elif args.command == 'reconcile':
        from nr_ai_qa.ldpc.recovery import reconcile_ldpc
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', args.run_id):
            raise ValueError('Invalid run ID')
        if not args.recovery_case or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', args.recovery_case):
            raise ValueError('Registered recovery case is required')
        run_root = (ROOT / 'reports/ldpc_v1' / args.run_id).resolve()
        allowed = (ROOT / 'reports/ldpc_v1').resolve()
        folder = (run_root / 'recovery' / args.recovery_case).resolve()
        if not run_root.is_relative_to(allowed) or not folder.is_relative_to(run_root / 'recovery'):
            raise ValueError('Recovery path outside run')
        entries = json.loads((run_root / 'recovery_bundles.json').read_text())
        selected = next(x for x in entries if x['case_id'] == args.recovery_case)
        if selected['identity']['run_id'] != args.run_id or selected['identity']['case_id'] != args.recovery_case:
            raise ValueError('Recovery identity mismatch')
        print(json.dumps(reconcile_ldpc(folder, selected['identity'])))
    else:
        ledger = None
        if args.budget_ledger or args.budget_run_id:
            if not args.budget_ledger or not args.budget_run_id:
                raise ValueError('Budget ledger path and run ID are both required')
            path = Path(args.budget_ledger).resolve()
            if not path.is_relative_to((ROOT / 'reports/ldpc_e2e').resolve()) or not path.parent.is_dir():
                raise ValueError('Budget ledger outside prepared E2E report directory')
            from nr_ai_qa.ldpc.budget import BudgetLedger
            ledger = BudgetLedger(path, args.budget_run_id, 200)
        print(execute(ROOT / 'reports/ldpc_v1' / args.run_id, args.max_cases, args.max_gpu_seconds,
                      args.max_rounds, args.max_tb, args.max_llm_calls, args.focus, args.approved_regression,
                      args.request, args.request_sha256, ledger, args.synthetic_change_path))


if __name__ == '__main__':
    main()
