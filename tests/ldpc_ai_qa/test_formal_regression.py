"""Selection must bind change, registered cases and independent verification."""
import pytest
from nr_ai_qa.ldpc.cli import execution_bundle
from nr_ai_qa.ldpc.regression import plan_formal_regression
from nr_ai_qa.ldpc.execution import check_plan


@pytest.fixture(scope='module')
def bundle():
    return execution_bundle()


def test_ldpc_change_selects_registered_mandatory_cases(bundle):
    identity = {'run_id': 'fixture'}
    out = plan_formal_regression(bundle, ['src/nr_ai_qa/adapters/ldpc_adapter.py'], [], identity, 10)
    assert out['status'] == 'READY'
    assert {'GOLD-QPSK', 'GOLD-BG1'} <= set(out['selected_case_ids'])
    assert out['uncovered_requirements'] == []
    assert {c['case_id'] for c in check_plan(out['frozen_plan'], identity)} == set(out['selected_case_ids'])


def test_unknown_change_and_insufficient_budget_fail_closed(bundle):
    identity = {'run_id': 'fixture'}
    assert plan_formal_regression(bundle, ['unknown.py'], [], identity, 10)['status'] == 'IMPACT_REVIEW_REQUIRED'
    out = plan_formal_regression(bundle, ['src/nr_ai_qa/adapters/ldpc_adapter.py'], [], identity, 1)
    assert out['status'] == 'PLAN_BLOCKED'
    assert out.get('frozen_plan') is None


def test_requirement_verifier_does_not_trust_planner_copy(bundle):
    forged = dict(bundle, requirements=[])
    out = plan_formal_regression(forged, ['src/nr_ai_qa/adapters/ldpc_adapter.py'], [], {'run_id':'fixture'}, 10)
    assert out['status'] == 'READY'
    assert out['uncovered_requirements'] == []


def test_pending_candidate_not_selected_but_isolated_review_is_bound(bundle):
    from nr_ai_qa.ldpc.bank import make_candidate
    from nr_ai_qa.regression.policy import review
    case = next(c['input_parameters'] for c in bundle['candidates'] if c['candidate_id'] == 'BG-R067')
    candidate = make_candidate(case, ['fixture/evidence.json'], 'a' * 64, evidence_status='EVIDENCE_QUALIFIED')
    paths = ['src/nr_ai_qa/adapters/ldpc_adapter.py']
    pending = plan_formal_regression(bundle, paths, [candidate], {'run_id':'fixture'}, 10)
    assert 'BG-R067' not in pending['selected_case_ids']
    assert 'LDPC-BG-BOUNDARY' in pending['unapproved_relevant_candidates']
    decision = review(candidate, 'fixture-reviewer', 'APPROVED', 'host-only synthetic fixture', 1)
    approved = dict(candidate, review=decision, review_status='APPROVED')
    selected = plan_formal_regression(bundle, paths, [approved], {'run_id':'fixture'}, 10)
    assert 'BG-R067' in selected['selected_case_ids']
    assert selected['frozen_plan']['regression_binding']['candidate_reviews'][0]['revision'] == 1
    assert plan_formal_regression(bundle, paths, [dict(approved, regression_revision=2)],
                                  {'run_id':'fixture'}, 10)['selected_case_ids'] == ['GOLD-QPSK', 'GOLD-BG1']


def test_isolated_approved_rv_asset_can_enter_change_plan(bundle):
    from nr_ai_qa.ldpc.bank import make_candidate
    from nr_ai_qa.regression.policy import review
    cid = 'GENERATED-GOLD-QPSK-RV1'
    case = next(c['input_parameters'] for c in bundle['candidates'] if c['candidate_id'] == cid)
    asset = make_candidate(case, ['fixture/rv.json'], 'a' * 64, evidence_status='EVIDENCE_QUALIFIED',
                           kind='RV_RATE_MATCHING')
    approved = dict(asset, review=review(asset, 'fixture', 'APPROVED', 'host fixture', 1), review_status='APPROVED')
    out = plan_formal_regression(bundle, ['src/nr_ai_qa/adapters/ldpc_adapter.py'], [approved], {'run_id':'fixture'}, 10)
    assert cid in out['selected_case_ids']
    assert out['frozen_plan']['regression_binding']['candidate_reviews'][0]['revision'] == 1


def test_approved_case_cannot_borrow_another_cases_oracle(bundle):
    from nr_ai_qa.ldpc.bank import make_candidate
    from nr_ai_qa.regression.policy import review, candidate_digest
    cid = 'GENERATED-GOLD-QPSK-RV1'
    case = next(c['input_parameters'] for c in bundle['candidates'] if c['candidate_id'] == cid)
    asset = make_candidate(case, ['fixture/rv.json'], 'a' * 64, evidence_status='EVIDENCE_QUALIFIED',
                           kind='RV_RATE_MATCHING')
    asset['required_oracle_ids'] = ['paired_fault_detection']
    asset['candidate_sha256'] = candidate_digest(asset)
    approved = dict(asset, review=review(asset, 'fixture', 'APPROVED', 'host fixture', 1), review_status='APPROVED')
    with pytest.raises(ValueError, match='oracle'):
        plan_formal_regression(bundle, ['src/nr_ai_qa/adapters/ldpc_adapter.py'], [approved], {'run_id':'fixture'}, 10)


def test_unknown_change_is_blocked_by_formal_executor_before_preflight(bundle, tmp_path, monkeypatch):
    import json
    import nr_ai_qa.ldpc.cli as cli
    import nr_ai_qa.ldpc.bank as bank
    from nr_ai_qa.regression.provenance import digest
    run = tmp_path / 'reports/ldpc_v1/test-run'
    run.mkdir(parents=True)
    source = {'files':[]}
    identity = {'run_id':'test-run', 'model_sha256':digest(bundle['model']),
                'candidate_pool_sha256':digest(bundle['candidates'])}
    for name, value in [('source_manifest.json',source), ('run_identity.json',identity),
                        ('ai_risk_requests.json', {'priority_ids':[]})]:
        (run / name).write_text(json.dumps(value))
    monkeypatch.setattr(cli, 'ROOT', tmp_path)
    monkeypatch.setattr(cli, 'source_manifest', lambda: source)
    monkeypatch.setattr(cli, 'execution_bundle', lambda: bundle)
    monkeypatch.setattr(bank, 'load_bank', lambda: [])
    monkeypatch.setattr(cli, 'run_image_preflight', lambda *args: pytest.fail('GPU preflight was called'))
    with pytest.raises(ValueError, match='IMPACT_REVIEW_REQUIRED'):
        cli.execute(run, 4, 60, 1, 0, 0, synthetic_change_paths=['unknown.py'])
