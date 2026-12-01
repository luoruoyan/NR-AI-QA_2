"""The formal plan reserves slots before any GPU worker can be started."""
import pytest
from nr_ai_qa.ldpc.budget import BudgetLedger
from nr_ai_qa.ldpc.execution import freeze_plan, reserve_plan
from nr_ai_qa.qa.runner import load_profiles, validate_case


def case(name):
    return validate_case(load_profiles()[name]).model_dump(mode='json')


def test_frozen_plan_charges_fault_control_and_awgn_frames(tmp_path):
    identity = {'run_id': 'host-test'}
    cases = [case('GOLD-QPSK'), case('FAULT-RM-FLIP'), case('AWGN-SMOKE')]
    plan = freeze_plan(identity, 1, cases)
    ledger = BudgetLedger(tmp_path / 'ledger.sqlite3', 'e2e', 200)
    attempts = reserve_plan(ledger, plan, identity)
    assert len(attempts) == 3
    assert ledger.snapshot()['used_slots'] == 1 + 2 + cases[2]['samples']
    for row in ledger.snapshot()['attempts']:
        entry = next(e for e in plan['cases'] if e['case_id'] == row['case_id'])
        assert row['input_sha256'] == entry['input_sha256']
        assert row['repetition_index'] == 0
    with pytest.raises(ValueError):
        reserve_plan(ledger, plan, identity)


def test_tampered_plan_never_spends_or_dispatches(tmp_path):
    identity = {'run_id': 'host-test'}
    plan = freeze_plan(identity, 1, [case('GOLD-QPSK')])
    plan['cases'][0]['input']['seed'] += 1
    ledger = BudgetLedger(tmp_path / 'ledger.sqlite3', 'e2e', 200)
    with pytest.raises(ValueError):
        reserve_plan(ledger, plan, identity)
    assert ledger.snapshot()['used_slots'] == 0


def test_worker_is_not_launched_after_budget_exhaustion(tmp_path, monkeypatch):
    import nr_ai_qa.ldpc.cli as cli
    identity = {'run_id': 'host-test'}
    plan = freeze_plan(identity, 1, [case('GOLD-QPSK')])
    ledger = BudgetLedger(tmp_path / 'ledger.sqlite3', 'e2e', 1)
    ledger.reserve('previous', 'prior-case', 'a' * 64, 1, 'f' * 64, 0)
    monkeypatch.setattr(cli.subprocess, 'Popen', lambda *a, **kw: pytest.fail('worker was started'))
    with pytest.raises(ValueError, match='budget'):
        cli.run_budgeted_worker(['never'], tmp_path, {}, tmp_path / 'log', tmp_path / 'cid',
                                99999999999, ledger, plan, identity)
    assert ledger.snapshot()['used_slots'] == 1


@pytest.mark.parametrize('returncode,expected', [(0, 'EXECUTED'), (1, 'FAILED')])
def test_worker_attempt_is_recorded_without_assuming_qualification(tmp_path, monkeypatch, returncode, expected):
    import nr_ai_qa.ldpc.cli as cli
    identity = {'run_id': 'host-test'}
    plan = freeze_plan(identity, 1, [case('GOLD-QPSK')])
    ledger = BudgetLedger(tmp_path / 'ledger.sqlite3', 'e2e', 10)
    class FakeWorker:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def wait(self, timeout): return returncode
    monkeypatch.setattr(cli.subprocess, 'Popen', lambda *a, **kw: FakeWorker())
    assert cli.run_budgeted_worker(['fixture'], tmp_path, {}, tmp_path / 'log', tmp_path / 'cid',
                                   99999999999, ledger, plan, identity) == returncode
    record = ledger.snapshot()
    assert record['used_slots'] == 1
    assert record['attempts'][0]['status'] == expected


def test_launch_error_keeps_slots_reserved_for_manual_review(tmp_path, monkeypatch):
    import nr_ai_qa.ldpc.cli as cli
    identity = {'run_id': 'host-test'}
    plan = freeze_plan(identity, 1, [case('GOLD-QPSK')])
    ledger = BudgetLedger(tmp_path / 'ledger.sqlite3', 'e2e', 10)
    def fail(*args, **kwargs):
        raise OSError('fixture launch error')
    monkeypatch.setattr(cli.subprocess, 'Popen', fail)
    with pytest.raises(OSError):
        cli.run_budgeted_worker(['fixture'], tmp_path, {}, tmp_path / 'log', tmp_path / 'cid',
                                99999999999, ledger, plan, identity)
    assert ledger.snapshot()['used_slots'] == 1
    assert ledger.snapshot()['attempts'][0]['status'] == 'RESERVED'
