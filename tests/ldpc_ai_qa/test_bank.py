import pytest
from nr_ai_qa.ldpc.bank import make_candidate, select_approved, freeze_approved
from nr_ai_qa.qa.runner import load_profiles, validate_case
from nr_ai_qa.regression.policy import review
from nr_ai_qa.regression.review_store import record_review


def test_pending_not_selected_and_approval_is_revision_bound(tmp_path):
    case = validate_case(load_profiles()['BG-R067']).model_dump(mode='json')
    candidate = make_candidate(case, ['fixture/evidence.json'], 'a'*64, evidence_status='EVIDENCE_QUALIFIED')
    assert select_approved([candidate], 'PHY_COMPONENT_CHANGE') == []
    decision = review(candidate, 'test-reviewer', 'APPROVED', 'host fixture only', 1)
    record_review(tmp_path, decision, candidate)
    approved = dict(candidate, review=decision, review_status='APPROVED')
    assert select_approved([approved], 'PHY_COMPONENT_CHANGE')[0]['regression_id'] == 'LDPC-BG-BOUNDARY'
    identity = {'run_id': 'host-fixture', 'source_sha256': '1'*64, 'model_sha256': '2'*64}
    plan = freeze_approved([approved], 'PHY_COMPONENT_CHANGE', identity)
    assert plan['plan']['cases'][0]['case_id'] == 'BG-R067'
    assert plan['candidate_revisions'][0]['candidate_sha256'] == candidate['candidate_sha256']
    assert not select_approved([dict(approved, regression_revision=2)], 'PHY_COMPONENT_CHANGE')
    assert not select_approved([approved], 'HARNESS_CHANGE')


def test_cannot_approve_incomplete_evidence():
    case = validate_case(load_profiles()['BG-R067']).model_dump(mode='json')
    candidate = make_candidate(case, ['fixture/evidence.json'], 'a'*64, evidence_status='EVIDENCE_INVALID')
    with pytest.raises(ValueError):
        review(candidate, 'test-reviewer', 'APPROVED', 'fixture', 1)


def test_pending_candidate_blocks_before_gpu_preflight(tmp_path, monkeypatch):
    import json
    import nr_ai_qa.ldpc.cli as cli
    import nr_ai_qa.ldpc.bank as bank
    from nr_ai_qa.regression.provenance import digest
    case = validate_case(load_profiles()['BG-R067']).model_dump(mode='json')
    candidate = make_candidate(case, ['fixture/evidence.json'], 'a'*64, evidence_status='EVIDENCE_QUALIFIED')
    pool = {'model': {'version':'host-fixture'}, 'candidates': [{'candidate_id':'BG-R067', 'input_parameters':case}]}
    source = {'files':[{'relative_path':'test', 'sha256':'0'*64}]}
    run = tmp_path / 'reports/ldpc_v1/test-run'
    run.mkdir(parents=True)
    identity = {'run_id':'test-run', 'model_sha256':digest(pool['model']), 'candidate_pool_sha256':digest(pool['candidates'])}
    for name, data in [('source_manifest.json', source), ('run_identity.json', identity), ('ai_risk_requests.json', {'priority_ids':[]})]:
        (run/name).write_text(json.dumps(data))
    monkeypatch.setattr(cli, 'ROOT', tmp_path)
    monkeypatch.setattr(cli, 'source_manifest', lambda: source)
    monkeypatch.setattr(cli, 'execution_bundle', lambda: pool)
    monkeypatch.setattr(bank, 'load_bank', lambda: [candidate])
    monkeypatch.setattr(cli, 'run_image_preflight', lambda *args: pytest.fail('GPU preflight must not start'))
    with pytest.raises(ValueError, match='No human-approved'):
        cli.execute(run, 1, 60, 1, 0, 0, approved_regression=True)
