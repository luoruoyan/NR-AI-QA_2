"""Host-only checks for the separately approved LDPC request boundary."""
from copy import deepcopy

import pytest

from nr_ai_qa.ldpc.cli import execution_bundle
from nr_ai_qa.ldpc.execution import freeze_plan, validate_requested_plan
from nr_ai_qa.regression.provenance import digest


@pytest.fixture
def request_bundle():
    bundle = execution_bundle()
    candidates = {row['candidate_id']: row for row in bundle['candidates']}
    cases = [candidates[c]['input_parameters'] for c in ('GOLD-QPSK', 'GOLD-BG1')]
    identity = {'run_id': 'request', 'source_sha256': 'a' * 64,
                'oracle_sha256': 'b' * 64, 'model_sha256': digest(bundle['model']),
                'candidate_pool_sha256': digest(bundle['candidates']),
                'policy_sha256': 'c' * 64, 'sdk_commit': 'd' * 40}
    plan = freeze_plan(identity, 1, cases)
    request = {'status': 'READY_FOR_GPU_AUTHORIZATION', 'run_id': 'request',
               'requested_new_case_count': 2, 'requested_gpu_seconds': 300,
               'max_llm_calls': 0, 'case_ids': [x['case_id'] for x in cases],
               'case_inputs': cases, 'plan_sha256': plan['plan_sha256'],
               **{k: identity[k] for k in ('source_sha256', 'oracle_sha256',
                    'model_sha256', 'candidate_pool_sha256')}}
    actual_identity = {**identity, 'run_id': 'actual'}
    return request, plan, actual_identity, bundle


def test_requested_plan_exact_binding(request_bundle):
    request, plan, identity, bundle = request_bundle
    assert validate_requested_plan(request, plan, identity, bundle, 2, 300, 0) == request['case_ids']


@pytest.mark.parametrize('mutation', ['plan_input', 'request_input', 'source', 'oracle',
                                      'candidate_pool', 'run_id', 'case_order', 'budget'])
def test_requested_plan_rejects_changed_bindings(request_bundle, mutation):
    request, plan, identity, bundle = deepcopy(request_bundle)
    max_cases = 2
    if mutation == 'plan_input':
        plan['cases'][0]['input']['seed'] += 1
    elif mutation == 'request_input':
        request['case_inputs'][0]['seed'] += 1
    elif mutation in ('source', 'oracle', 'candidate_pool'):
        identity[{'source': 'source_sha256', 'oracle': 'oracle_sha256',
                  'candidate_pool': 'candidate_pool_sha256'}[mutation]] = '0' * 64
    elif mutation == 'run_id':
        request['run_id'] = 'different'
    elif mutation == 'case_order':
        request['case_ids'].reverse()
    elif mutation == 'budget':
        max_cases = 3
    with pytest.raises(ValueError):
        validate_requested_plan(request, plan, identity, bundle, max_cases, 300, 0)


def test_request_does_not_itself_authorize_gpu(request_bundle):
    request, plan, identity, bundle = request_bundle
    request['status'] = 'HOST_NOT_VERIFIED'
    with pytest.raises(ValueError):
        validate_requested_plan(request, plan, identity, bundle, 2, 300, 0)


def test_bad_request_is_rejected_before_gpu_preflight(tmp_path, monkeypatch, request_bundle):
    import json
    from nr_ai_qa.ldpc import cli

    request, plan, identity, bundle = request_bundle
    root = tmp_path / 'reports/ldpc_v1/actual'
    root.mkdir(parents=True)
    request_dir = tmp_path / 'reports/ldpc_v1_1/request'
    request_dir.mkdir(parents=True)
    request_path = request_dir / 'request.json'
    request_path.write_text(json.dumps(request))
    (request_dir / 'frozen_plan.json').write_text(json.dumps(plan))
    (root / 'run_identity.json').write_text(json.dumps(identity))
    (root / 'source_manifest.json').write_text(json.dumps({'fixture': True}))
    (root / 'ai_risk_requests.json').write_text(json.dumps({'live_calls': 0}))
    monkeypatch.setattr(cli, 'ROOT', tmp_path)
    monkeypatch.setattr(cli, 'source_manifest', lambda: {'fixture': True})
    monkeypatch.setattr(cli, 'execution_bundle', lambda: bundle)
    monkeypatch.setattr(cli, 'run_image_preflight', lambda *a, **kw: pytest.fail('GPU preflight called'))
    with pytest.raises(ValueError, match='hash'):
        cli.execute(root, 2, 300, 1, 0, 0, request_path=request_path, request_sha256='0' * 64)
