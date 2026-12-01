import pytest
from nr_ai_qa.ldpc.cli import prioritize_candidates, verified_ai_priorities
from nr_ai_qa.regression.provenance import digest


def test_accepted_registered_candidate_outside_default_order_is_prioritized():
    prior = ['BG-R067', 'GOLD-QPSK', 'GOLD-BG1', 'OLD']
    result = prioritize_candidates(prior, ['NEW'], set(prior + ['NEW']))
    assert result[:3] == prior[:3]
    assert result[3:] == ['NEW', 'OLD']


def test_unregistered_or_duplicate_ai_ids_do_not_change_pool():
    prior = ['BG-R067', 'GOLD-QPSK', 'GOLD-BG1', 'OLD']
    assert prioritize_candidates(prior, ['FAKE', 'OLD', 'OLD'], set(prior)) == prior


def test_execution_rechecks_stored_model_suggestion():
    candidate = {'candidate_id': 'C1', 'requirement_ids': ['R-BG'], 'coverage_obligations': [],
                 'expected_oracles': ['native_geometry'], 'estimated_cost': 1}
    bundle = {'model': {'id':'test'}, 'candidates': [candidate]}
    context = {'model_sha256': digest(bundle['model']), 'candidates': [candidate],
               'budget': {'max_recommendations': 3}}
    response = {'model_sha256': context['model_sha256'], 'recommendations': [
        {'candidate_id': 'C1', 'requirement_ids':['R-BG'], 'reason':'test', 'priority':'HIGH'}]}
    ai = {'status':'ACCEPTED', 'mode':'MOCK', 'context':context, 'response':response, 'priority_ids':['C1']}
    assert verified_ai_priorities(ai, bundle) == ['C1']
    ai['priority_ids'] = ['C2']
    with pytest.raises(ValueError):
        verified_ai_priorities(ai, bundle)


def test_forged_accepted_advice_stops_before_gpu_preflight(tmp_path, monkeypatch):
    import json
    import nr_ai_qa.ldpc.cli as cli
    root = tmp_path / 'reports/ldpc_v1/run'
    root.mkdir(parents=True)
    (tmp_path / 'configs/regression').mkdir(parents=True)
    (tmp_path / 'configs/regression/runtime_paths.json').write_text('{"paths":["/usr/lib/libcuda.so"]}')
    bundle = {'model': {'id':'test'}, 'candidates': []}
    source = {'files': []}
    for name, value in [('run_identity.json', {'run_id':'run', 'model_sha256':digest(bundle['model']),
                                               'candidate_pool_sha256':digest([])}),
                        ('source_manifest.json', source),
                        ('ai_risk_requests.json', {'status':'ACCEPTED','mode':'LIVE', 'priority_ids':['FAKE']})]:
        (root / name).write_text(json.dumps(value))
    monkeypatch.setattr(cli, 'ROOT', tmp_path)
    monkeypatch.setattr(cli, 'source_manifest', lambda: source)
    monkeypatch.setattr(cli, 'execution_bundle', lambda: bundle)
    monkeypatch.setattr(cli, 'run_image_preflight', lambda *args: pytest.fail('GPU preflight was called'))
    with pytest.raises(ValueError, match='AI context'):
        cli.execute(root, 1, 60, 1, 0, 0)


def test_feedback_priority_is_deduplicated_before_freezing():
    from nr_ai_qa.ldpc.cli import remaining_priorities
    priority = ['BG-R067-ABOVE', 'F01-TB-CRC', 'BG-R067-ABOVE', 'GOLD-QPSK']
    assert remaining_priorities(priority, {'GOLD-QPSK'}, {'BG-R067-ABOVE', 'F01-TB-CRC'}) == [
        'BG-R067-ABOVE', 'F01-TB-CRC'
    ]
