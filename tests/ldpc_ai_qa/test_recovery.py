import json
from pathlib import Path
import pytest
from nr_ai_qa.ldpc.recovery import reconcile_ldpc, journal_bundle
from nr_ai_qa.regression.provenance import digest


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    import nr_ai_qa.ldpc.recovery as module
    identity = {'run_id':'test', 'change_sha256':'1'*64, 'plan_sha256':'2'*64,
                'sdk_commit':'3'*40, 'oracle_sha256':'4'*64, 'case_id':'CASE-1',
                'input_sha256':'5'*64, 'probe_sha256':'6'*64, 'source_sha256':'7'*64,
                'model_sha256':'8'*64}
    for filename in module.REQUIRED_FILES:
        (tmp_path / filename).write_text('{}' if filename.endswith('.json') else 'test')
    monkeypatch.setattr(module, '_qualify_bundle', lambda *args: True)
    journal_bundle(tmp_path, identity)
    return tmp_path, identity


def test_complete_and_duplicate_reconciliation(bundle):
    root, identity = bundle
    assert reconcile_ldpc(root, identity)['status'] == 'RECOVERED_VALIDATED'
    assert reconcile_ldpc(root, identity)['status'] == 'ALREADY_COUNTED_NO_REEXECUTION'


def test_concurrent_reconciliation_has_one_writer(bundle, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier, Lock
    from pathlib import Path
    import nr_ai_qa.ldpc.recovery as module
    root, identity = bundle
    barrier, guard = Barrier(2, timeout=2), Lock()
    original_exists = Path.exists
    calls = [0]
    def synchronised_exists(path):
        result = original_exists(path)
        if path.name == 'recovered_checkpoint.json':
            with guard:
                calls[0] += 1
                sync = calls[0] <= 2
            if sync:
                try:
                    barrier.wait()
                except Exception:
                    pass
        return result
    monkeypatch.setattr(Path, 'exists', synchronised_exists)
    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(lambda _: reconcile_ldpc(root, identity)['status'], range(2)))
    assert statuses.count('RECOVERED_VALIDATED') == 1
    assert statuses.count('ALREADY_COUNTED_NO_REEXECUTION') == 1


@pytest.mark.parametrize('field', ['input_sha256', 'sdk_commit', 'oracle_sha256', 'plan_sha256', 'source_sha256', 'model_sha256'])
def test_binding_mismatch_cannot_recover(bundle, field):
    root, identity = bundle
    changed = dict(identity, **{field: '0' * len(identity[field])})
    assert reconcile_ldpc(root, changed)['status'] in {'NEEDS_MANUAL_REVIEW', 'EVIDENCE_INVALID'}


def test_changed_evidence_is_invalid(bundle):
    root, identity = bundle
    (root / 'result.json').write_text('{"changed":true}')
    assert reconcile_ldpc(root, identity)['status'] == 'EVIDENCE_INVALID'


def test_missing_exit_journal_needs_review(bundle):
    root, identity = bundle
    (root / 'exit.json').unlink()
    assert reconcile_ldpc(root, identity)['status'] == 'NEEDS_MANUAL_REVIEW'


def test_complete_synthetic_host_fixture_runs_independent_checks(tmp_path, monkeypatch):
    import numpy as np
    import nr_ai_qa.ldpc.recovery as module
    from nr_ai_qa.ldpc.execution import freeze_plan
    from nr_ai_qa.qa.coverage_registry import IMAGE_DIGEST
    from nr_ai_qa.qa.oracle import geometry, matched_indices, matched_reference, segmented_reference
    from nr_ai_qa.qa.runner import PINNED_COMMIT, hash_array, load_profiles, validate_case

    case = validate_case(load_profiles()['GOLD-QPSK']).model_dump(mode='json')
    geo = geometry(case['tb_size'], case['code_rate'])
    source = {'files': [{'relative_path':'src/nr_ai_qa/qa/oracle.py', 'sha256':'4'*64}]}
    plan_identity = {'run_id':'test', 'source_sha256':digest(source), 'oracle_sha256':'4'*64,
                     'model_sha256':'8'*64, 'sdk_commit':PINNED_COMMIT}
    plan = freeze_plan(plan_identity, 1, [case])
    payload = np.arange(case['tb_size']//8, dtype=np.uint8)
    encoded = (np.arange(geo.n, dtype=np.uint8) % 2).reshape(-1, 1)
    segmented = np.zeros((geo.k, 1), dtype=np.uint8)
    segmented[:geo.k_prime] = segmented_reference(payload, geo)
    encoded[:geo.k_prime-2*geo.z] = segmented[2*geo.z:geo.k_prime]
    matched = matched_reference(encoded, matched_indices(geo, validate_case(case).g, validate_case(case).mod_order, case['rv']))
    np.savez(tmp_path/'arrays.npz', payload_bytes=payload, encoded=encoded, segmented=segmented,
             matched=matched, received_bytes=payload)
    actual = {'gpu_execution_started':True, 'payload_sha256':hash_array(payload), 'encoded_sha256':hash_array(encoded),
              'matched_sha256':hash_array(matched), 'received_sha256':hash_array(payload),
              'checks':{k:True for k in ('native_geometry','crc_and_segmentation','rate_matching_bits','payload_recovered','tb_crc_pass')},
              'environment':{'commit':PINNED_COMMIT,'compute_capability':'9.0','image_digest':IMAGE_DIGEST}}
    result = {'case_id':case['case_id'], 'test_parameters':case,'status':'PASS','SDK_commit':PINNED_COMMIT,
              'GPU':'NVIDIA H20','CUDA_version':'13.3','actual_result':actual}
    probe = {'case_id':case['case_id'],'input_sha256':digest(case), 'sdk_helper_bg':geo.bg,
             'sdk_helper_k':geo.k, 'sdk_qm':validate_case(case).mod_order, 'sdk_rate_numerator':int(case['code_rate'] * 1024)}
    for name, data in [('input.json',case),('result.json',result),('probe.json',probe),('plan.json',plan),
                       ('source_before.json',source),('source_after.json',source),('runtime_loaded.json',{}),
                       ('image_before.json',{}),('image_after.json',{})]:
        (tmp_path/name).write_text(json.dumps(data))
    (tmp_path/'container.log').write_text('SYNTHETIC HOST TEST ONLY')
    identity = {'run_id':'test','change_sha256':'1'*64,'plan_sha256':plan['plan_sha256'],
                'sdk_commit':PINNED_COMMIT,'oracle_sha256':'4'*64,'case_id':case['case_id'],
                'input_sha256':digest(case),'probe_sha256':module._sha(tmp_path/'probe.json'),
                'source_sha256':digest(source),'model_sha256':'8'*64}
    exit_info = {'returncode':0,'plan_sha256':plan['plan_sha256'], 'result_sha256':module._sha(tmp_path/'result.json'),
                 'probe_sha256':module._sha(tmp_path/'probe.json'), 'log_sha256':module._sha(tmp_path/'container.log')}
    (tmp_path/'exit.json').write_text(json.dumps(exit_info))
    monkeypatch.setattr(module, 'qualify_core', lambda *args: {'status':'CORE_RUNTIME_QUALIFIED'})
    module.journal_bundle(tmp_path, identity)
    assert module.reconcile_ldpc(tmp_path, identity)['status'] == 'RECOVERED_VALIDATED'
