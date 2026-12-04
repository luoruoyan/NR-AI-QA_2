import hashlib
import json
import pytest
from scripts.budgeted_gpu_pytest import allocate, canonical_plan_sha, validate_plan
from nr_ai_qa.ldpc.budget import BudgetLedger


def test_reservations_use_separate_existing_authorizations_and_survive_restart(tmp_path):
    ledgers=[BudgetLedger(tmp_path/'a.sqlite','old',10),BudgetLedger(tmp_path/'b.sqlite','new',10)]
    chosen=allocate(tmp_path/'lock',ledgers,'attempt','case','a'*64,8,'b'*64)
    assert chosen.run_id=='old'
    assert BudgetLedger(tmp_path/'a.sqlite','old',10).snapshot()['used_slots']==8
    with pytest.raises(ValueError,match='Duplicate'):
        allocate(tmp_path/'lock',ledgers,'other','case','a'*64,8,'b'*64)
    assert ledgers[1].snapshot()['used_slots']==0


def test_budget_exhaustion_never_reserves_partial_attempt(tmp_path):
    ledgers=[BudgetLedger(tmp_path/'a.sqlite','a',5),BudgetLedger(tmp_path/'b.sqlite','b',5)]
    with pytest.raises(ValueError,match='budget'):
        allocate(tmp_path/'lock',ledgers,'attempt','case','a'*64,6,'b'*64)
    assert sum(x.snapshot()['used_slots'] for x in ledgers)==0


def test_plan_hash_and_test_file_binding_reject_tampering(tmp_path):
    test=tmp_path/'test_a.py';test.write_text('test content')
    body={'source_sha256':'a'*64,'nodes':[{'node_id':'test_a.py::test_x','estimated_slots':1,
            'test_file_sha256':hashlib.sha256(test.read_bytes()).hexdigest()}]}
    plan=body|{'plan_sha256':canonical_plan_sha(body)}
    validate_plan(plan,tmp_path,'a'*64)
    test.write_text('changed')
    with pytest.raises(ValueError,match='test file'):
        validate_plan(plan,tmp_path,'a'*64)
    with pytest.raises(ValueError,match='source'):
        validate_plan(plan,tmp_path,'b'*64)
