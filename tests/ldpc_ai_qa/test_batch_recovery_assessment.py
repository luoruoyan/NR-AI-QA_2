"""Host-only resume decisions; GPU evidence is never simulated as real."""
import pytest
from nr_ai_qa.ldpc.budget import BudgetLedger
from nr_ai_qa.ldpc.execution import freeze_plan, reserve_plan
from nr_ai_qa.ldpc.recovery import assess_batch_recovery
from nr_ai_qa.qa.runner import load_profiles, validate_case


@pytest.fixture
def prepared(tmp_path):
    identity = {'run_id':'fixture','source_sha256':'1'*64,'oracle_sha256':'2'*64,
                'model_sha256':'3'*64,'policy_sha256':'4'*64,'sdk_commit':'5'*40}
    case = validate_case(load_profiles()['GOLD-QPSK']).model_dump(mode='json')
    plan = freeze_plan(identity, 1, [case])
    ledger = BudgetLedger(tmp_path/'budget.sqlite3', 'fixture-budget', 10)
    return tmp_path, identity, plan, ledger


def test_unknown_started_case_is_never_automatically_retried(prepared):
    root, identity, plan, ledger = prepared
    reserve_plan(ledger, plan, identity)
    out = assess_batch_recovery(root, plan, identity, ledger, {})
    assert out['cases'][0]['state'] == 'NEEDS_MANUAL_REVIEW'
    assert not out['ready_case_ids']


def test_changed_identity_is_rejected(prepared):
    root, identity, plan, ledger = prepared
    with pytest.raises(ValueError):
        assess_batch_recovery(root, plan, dict(identity, oracle_sha256='0'*64), ledger, {})


def test_missing_dispatch_record_is_not_proof_of_nonexecution(prepared):
    root, identity, plan, ledger = prepared
    out = assess_batch_recovery(root, plan, identity, ledger, {})
    assert out['cases'][0]['state'] == 'NEEDS_MANUAL_REVIEW'
    assert not out['ready_case_ids']
    assert out['new_gpu_executions'] == 0


def test_formal_resume_entry_does_not_start_gpu_for_unknown_attempt(prepared, monkeypatch):
    import json
    import nr_ai_qa.ldpc.cli as cli
    root, identity, plan, ledger = prepared
    run = root / 'reports/ldpc_v1/fixture'
    run.mkdir(parents=True)
    source = {'files':[]}
    from nr_ai_qa.regression.provenance import digest
    identity['source_sha256'] = digest(source)
    plan = freeze_plan(identity, 1, [plan['cases'][0]['input']])
    (run/'run_identity.json').write_text(json.dumps(identity))
    (run/'source_manifest.json').write_text(json.dumps(source))
    (run/'round_01_plan.json').write_text(json.dumps(plan))
    reserve_plan(ledger, plan, identity)
    monkeypatch.setattr(cli, 'ROOT', root)
    monkeypatch.setattr(cli, 'source_manifest', lambda: source)
    monkeypatch.setattr(cli, 'POLICY_SHA256', identity['policy_sha256'])
    monkeypatch.setattr(cli, 'PINNED_COMMIT', identity['sdk_commit'])
    monkeypatch.setattr(cli.subprocess, 'check_output', lambda *a, **kw: identity['sdk_commit'])
    monkeypatch.setattr(cli, 'run_image_preflight', lambda *a, **kw: pytest.fail('GPU preflight was called'))
    out = cli.assess_resume(run, 'round_01_plan.json', ledger)
    assert out['status'] == 'NEEDS_MANUAL_REVIEW'
    assert out['new_gpu_executions'] == 0
