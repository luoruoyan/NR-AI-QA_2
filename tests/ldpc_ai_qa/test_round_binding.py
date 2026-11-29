import copy
import pytest
from nr_ai_qa.ldpc.execution import check_plan, freeze_plan, validate_budget
from nr_ai_qa.regression.provenance import digest
from nr_ai_qa.qa.runner import load_profiles, validate_case


def identity():
    return {k: digest(k) for k in ('source_sha256','oracle_sha256','model_sha256','policy_sha256')} | {'run_id':'unit'}


def case():
    return validate_case(load_profiles()['GOLD-QPSK']).model_dump(mode='json')


def test_plan_hash_binds_seed_and_identity():
    plan = freeze_plan(identity(), 1, [case()])
    assert check_plan(plan, identity()) == [case()]
    altered = copy.deepcopy(plan)
    altered['cases'][0]['input']['seed'] += 1
    with pytest.raises(ValueError):
        check_plan(altered, identity())
    with pytest.raises(ValueError):
        check_plan(plan, identity() | {'run_id': 'other'})


def test_duplicate_cases_rejected():
    with pytest.raises(ValueError):
        freeze_plan(identity(), 1, [case(), case()])


@pytest.mark.parametrize('budget', [(51,100,3,32,4),(1,901,3,32,4),(1,60,4,32,4),(1,60,2,257,4),(1,60,2,64,11)])
def test_gpu_budget_limits(budget):
    with pytest.raises(ValueError):
        validate_budget(*budget)


def test_altered_plan_identity_cannot_be_recovered():
    plan = freeze_plan(identity(), 1, [case()])
    altered = copy.deepcopy(plan)
    altered['identity']['oracle_sha256'] = '0' * 64
    with pytest.raises(ValueError):
        check_plan(altered, identity())


def test_cli_plan_forwards_llm_budget(monkeypatch):
    import sys
    from nr_ai_qa.ldpc import cli
    calls = []
    monkeypatch.setattr(cli, 'create', lambda run_id, mode, replay, budget: calls.append((run_id, mode, budget)))
    monkeypatch.setattr(sys, 'argv', ['ldpc', 'plan', '--run-id', 'unit', '--mode', 'live', '--max-llm-calls', '0'])
    cli.main()
    assert calls == [('unit', 'live', 0)]
