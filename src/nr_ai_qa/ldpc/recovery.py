"""Fail-closed LDPC case reconciliation using the existing regression journal."""
import hashlib
import json
import os
from pathlib import Path
import re

import numpy as np
from nr_ai_qa.ldpc.execution import check_plan
from nr_ai_qa.ldpc.qualification import qualify, verify_fault_arrays
from nr_ai_qa.qa.coverage_registry import evidence_is_gpu
from nr_ai_qa.qa.oracle import first_difference, geometry, matched_indices, matched_reference, segmented_reference, mcs_parameters
from nr_ai_qa.qa.runner import hash_array, validate_case
from nr_ai_qa.regression.core_provenance import qualify_core
from nr_ai_qa.regression.provenance import digest
from nr_ai_qa.regression.recovery import reconcile

REQUIRED_FILES = ('input.json', 'result.json', 'probe.json', 'plan.json', 'exit.json',
                  'container.log', 'arrays.npz', 'source_before.json', 'source_after.json',
                  'runtime_loaded.json', 'image_before.json', 'image_after.json')
LEGACY_KEYS = ('run_id', 'change_sha256', 'plan_sha256', 'sdk_commit', 'oracle_sha256',
               'case_id', 'input_sha256', 'probe_sha256')


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _identity(identity):
    if set(identity) != set(LEGACY_KEYS) | {'source_sha256', 'model_sha256'}:
        raise ValueError('Identity fields missing')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', str(identity['run_id'])):
        raise ValueError('Invalid run')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', str(identity['case_id'])):
        raise ValueError('Invalid case')
    for key in set(identity) - {'run_id', 'case_id', 'sdk_commit'}:
        if not re.fullmatch(r'[a-f0-9]{64}', str(identity[key])):
            raise ValueError('Invalid hash')
    if not re.fullmatch(r'[a-f0-9]{40}', str(identity['sdk_commit'])):
        raise ValueError('Invalid SDK commit')


def journal_bundle(folder, identity):
    """Create an immutable per-case journal once all process artifacts exist."""
    folder = Path(folder).resolve()
    _identity(identity)
    files = {}
    for name in REQUIRED_FILES:
        path = folder / name
        if path.is_symlink() or not path.is_file():
            raise ValueError('Missing or unsafe artifact: ' + name)
        files[name] = _sha(path)
    journal = dict(identity, files=files, schema='ldpc-case-journal-v1')
    with (folder / 'journal.json').open('x', encoding='utf-8') as stream:
        json.dump(journal, stream, indent=2, sort_keys=True)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    return journal


def _qualify_bundle(folder, journal, identity):
    def read(name):
        return json.loads((folder / name).read_text())
    case = validate_case(read('input.json')).model_dump(mode='json')
    result, probe, plan, exit_info = (read(name) for name in ('result.json', 'probe.json', 'plan.json', 'exit.json'))
    source, after = read('source_before.json'), read('source_after.json')
    if (digest(source) != identity['source_sha256'] or source != after or
        next((x['sha256'] for x in source.get('files', []) if x['relative_path'] == 'src/nr_ai_qa/qa/oracle.py'), None) != identity['oracle_sha256']):
        raise ValueError('Source or Oracle mismatch')
    if (plan.get('plan_sha256') != identity['plan_sha256'] or
        plan['identity'].get('run_id') != identity['run_id'] or
        plan['identity'].get('source_sha256') != identity['source_sha256'] or
        plan['identity'].get('model_sha256') != identity['model_sha256'] or
        plan['identity'].get('sdk_commit') != identity['sdk_commit'] or
        case not in check_plan(plan, plan['identity'])):
        raise ValueError('Frozen plan mismatch')
    if (case['case_id'] != identity['case_id'] or digest(case) != identity['input_sha256'] or
        result.get('case_id') != case['case_id'] or result.get('test_parameters') != case or
        result.get('SDK_commit') != identity['sdk_commit'] or not evidence_is_gpu(result)):
        raise ValueError('Case or GPU binding mismatch')
    if (_sha(folder / 'probe.json') != identity['probe_sha256'] or
        probe.get('case_id') != case['case_id'] or probe.get('input_sha256') != identity['input_sha256']):
        raise ValueError('Probe binding mismatch')
    geo = geometry(case['tb_size'], case['code_rate'])
    if probe.get('sdk_helper_bg') != geo.bg or probe.get('sdk_helper_k') != geo.k:
        raise ValueError('SDK geometry probe mismatch')
    if case['mcs'] is not None:
        qm, rate = mcs_parameters(case['mcs'])
        if probe.get('sdk_qm') != qm or probe.get('sdk_rate_numerator') != int(rate * 1024):
            raise ValueError('SDK MCS probe mismatch')
    if (exit_info.get('returncode') != 0 or exit_info.get('plan_sha256') != identity['plan_sha256'] or
        exit_info.get('result_sha256') != _sha(folder / 'result.json') or
        exit_info.get('probe_sha256') != _sha(folder / 'probe.json') or
        exit_info.get('log_sha256') != _sha(folder / 'container.log')):
        raise ValueError('Exit journal mismatch')
    runtime = qualify_core(source, after, [read('runtime_loaded.json')], read('image_before.json'),
                           read('image_after.json'), [result['actual_result']['environment']])
    if runtime['status'] != 'CORE_RUNTIME_QUALIFIED':
        raise ValueError('Core runtime unqualified')
    if case['test_type'] in {'bg_probe', 'awgn'}:
        raise ValueError('Component/statistical recovery requires additional observations')
    if case['test_type'] == 'fault':
        if result.get('status') != 'EXPECTED_DETECTION' or not verify_fault_arrays(case, result, folder / 'arrays.npz'):
            raise ValueError('Fault arrays do not qualify')
        with np.load(folder / 'arrays.npz', allow_pickle=False) as arrays:
            geo = geometry(case['tb_size'], case['code_rate'])
            clean_payload, clean_encoded = arrays['clean_payload'], arrays['clean_encoded']
            expected_segments = segmented_reference(clean_payload, geo)
            expected_matched = matched_reference(clean_encoded, matched_indices(geo, validate_case(case).g,
                                                   validate_case(case).mod_order, case['rv']))
            clean_matched = arrays['clean_plain_matched'] if case['fault'] == 'scrambling_mismatch' else arrays['clean_matched']
            if (clean_encoded.shape != (geo.n, geo.count) or
                first_difference(expected_segments, arrays['clean_blocks'][:geo.k_prime]) is not None or
                not np.array_equal(expected_matched, clean_matched) or
                not np.array_equal(clean_payload, arrays['clean_received'])):
                raise ValueError('Independent clean-control oracle mismatch')
        checks = ['paired_fault_detection']
    else:
        with np.load(folder / 'arrays.npz', allow_pickle=False) as arrays:
            geo = geometry(case['tb_size'], case['code_rate'])
            payload, encoded = arrays['payload_bytes'], arrays['encoded']
            actual = result['actual_result']
            expected_segments = segmented_reference(payload, geo)
            if (encoded.shape != (geo.n, geo.count) or arrays['segmented'].shape != (geo.k, geo.count) or
                not np.isin(encoded, (0, 1)).all() or
                hash_array(payload) != actual.get('payload_sha256') or hash_array(encoded) != actual.get('encoded_sha256') or
                hash_array(arrays['matched']) != actual.get('matched_sha256') or
                hash_array(arrays['received_bytes']) != actual.get('received_sha256') or
                first_difference(expected_segments, arrays['segmented'][:geo.k_prime]) is not None or
                first_difference(expected_segments[2*geo.z:], encoded[:geo.k_prime-2*geo.z]) is not None or
                not np.array_equal(matched_reference(encoded, matched_indices(geo, case['g'] if 'g' in case else validate_case(case).g,
                                  validate_case(case).mod_order, case['rv'])), arrays['matched']) or
                not np.array_equal(payload, arrays['received_bytes'])):
                raise ValueError('Independent raw-array oracle mismatch')
        checks = ['native_geometry', 'crc_and_segmentation', 'rate_matching_bits', 'payload_recovered', 'tb_crc_pass']
    return bool(qualify(case, result, [{'obligation_id': 'recovery', 'required_checks': checks}])['qualified_obligations'])


def reconcile_ldpc(folder, identity):
    folder = Path(folder).resolve()
    try:
        _identity(identity)
        journal_path = folder / 'journal.json'
        if not journal_path.is_file() or any(not (folder / n).is_file() for n in REQUIRED_FILES):
            return {'status': 'NEEDS_MANUAL_REVIEW', 'reason': 'Complete original artifacts and exit journal required'}
        journal = json.loads(journal_path.read_text())
        if journal.get('schema') != 'ldpc-case-journal-v1' or any(journal.get(k) != v for k, v in identity.items()):
            return {'status': 'EVIDENCE_INVALID', 'reason': 'Identity mismatch'}
        if set(journal.get('files', {})) != set(REQUIRED_FILES) or any(_sha(folder / n) != journal['files'][n] for n in REQUIRED_FILES):
            return {'status': 'EVIDENCE_INVALID', 'reason': 'Artifact mismatch'}
        legacy = {k: identity[k] for k in LEGACY_KEYS}
        return reconcile(folder, legacy, lambda path, data: _qualify_bundle(path, data, identity))
    except (OSError, ValueError, KeyError, TypeError):
        return {'status': 'NEEDS_MANUAL_REVIEW', 'reason': 'Qualification failed'}


def assess_batch_recovery(root, plan, identity, ledger, bundle_refs):
    """Requalify known case bundles; missing dispatch records are not proof of nonexecution."""
    root = Path(root).resolve()
    cases = check_plan(plan, identity)
    snapshot = ledger.snapshot()
    if not isinstance(bundle_refs, dict):
        raise ValueError('Invalid recovery bundle index')
    results = []
    for case in cases:
        cid = case['case_id']
        attempts = [row for row in snapshot['attempts']
                    if row['plan_sha256'] == plan['plan_sha256'] and row['case_id'] == cid]
        state = 'NEEDS_MANUAL_REVIEW'
        reason = 'No complete evidence and dispatch binding'
        if len(attempts) == 1 and attempts[0]['input_sha256'] == digest(case) and attempts[0]['status'] == 'EXECUTED':
            ref = bundle_refs.get(cid)
            if isinstance(ref, dict):
                folder = (root / str(ref.get('folder', ''))).resolve()
                bound = ref.get('identity') or {}
                valid = (folder.is_relative_to(root) and bound.get('run_id') == identity.get('run_id') and
                         bound.get('case_id') == cid and bound.get('input_sha256') == digest(case) and
                         bound.get('plan_sha256') == plan['plan_sha256'] and
                         all(bound.get(k) == identity.get(k) for k in
                             ('source_sha256', 'oracle_sha256', 'model_sha256', 'sdk_commit')))
                if valid:
                    verdict = reconcile_ldpc(folder, bound)
                    if verdict['status'] in {'RECOVERED_VALIDATED', 'ALREADY_COUNTED_NO_REEXECUTION'}:
                        state, reason = 'EVIDENCE_QUALIFIED', verdict['status']
                    else:
                        state, reason = verdict['status'], verdict.get('reason', 'Qualification failed')
        results.append({'case_id':cid, 'state':state, 'reason':reason})
    return {'run_id':identity.get('run_id'), 'plan_sha256':plan['plan_sha256'], 'cases':results,
            'ready_case_ids':[], 'new_gpu_executions':0, 'remaining_budget':snapshot['remaining_slots'],
            'status':'NEEDS_MANUAL_REVIEW' if any(x['state'] != 'EVIDENCE_QUALIFIED' for x in results) else 'RECOVERED_VALIDATED'}


def prepare_case_bundle(folder, *, identity, plan, case, result, probe, raw_arrays,
                        container_log, source_before, source_after, runtime, image_before, image_after,
                        returncode):
    """Persist complete evidence after a successful process exit and runtime check."""
    import shutil
    folder = Path(folder)
    if folder.exists() or returncode != 0:
        raise ValueError('Recovery bundle exists or process did not complete successfully')
    case = validate_case(case).model_dump(mode='json')
    if (case['case_id'] != result.get('case_id') or case not in check_plan(plan, plan['identity']) or
        result.get('test_parameters') != case or probe.get('input_sha256') != digest(case)):
        raise ValueError('Invalid case binding')
    folder.mkdir(parents=True, exist_ok=False)
    def write(name, data):
        (folder / name).write_text(json.dumps(data, indent=2, sort_keys=True) + '\n')
    for name, data in [('input.json', case), ('result.json', result), ('probe.json', probe),
                       ('plan.json', plan), ('source_before.json', source_before), ('source_after.json', source_after),
                       ('runtime_loaded.json', runtime), ('image_before.json', image_before), ('image_after.json', image_after)]:
        write(name, data)
    shutil.copyfile(raw_arrays, folder / 'arrays.npz')
    shutil.copyfile(container_log, folder / 'container.log')
    case_identity = {'run_id': identity['run_id'], 'change_sha256': identity['model_sha256'],
                     'plan_sha256': plan['plan_sha256'], 'sdk_commit': identity['sdk_commit'],
                     'oracle_sha256': identity['oracle_sha256'], 'case_id': case['case_id'],
                     'input_sha256': digest(case), 'probe_sha256': _sha(folder / 'probe.json'),
                     'source_sha256': identity['source_sha256'], 'model_sha256': identity['model_sha256']}
    write('exit.json', {'returncode': returncode, 'plan_sha256': plan['plan_sha256'],
                        'result_sha256': _sha(folder / 'result.json'), 'probe_sha256': _sha(folder / 'probe.json'),
                        'log_sha256': _sha(folder / 'container.log')})
    journal_bundle(folder, case_identity)
    return case_identity
