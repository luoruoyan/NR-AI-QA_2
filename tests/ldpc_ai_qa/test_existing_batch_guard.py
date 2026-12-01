import json
import pytest


@pytest.mark.parametrize('prior_file', ['checkpoint.json', 'round_01_plan.json'])
def test_interrupted_run_cannot_be_blindly_reexecuted(tmp_path, monkeypatch, prior_file):
    import nr_ai_qa.ldpc.cli as cli
    from nr_ai_qa.regression.provenance import digest
    root = tmp_path / 'reports/ldpc_v1/existing'
    root.mkdir(parents=True)
    (tmp_path / 'configs/regression').mkdir(parents=True)
    (tmp_path / 'configs/regression/runtime_paths.json').write_text('{"paths": ["/usr/lib/libcuda.so"]}')
    model, pool, source = {'version':'fixture'}, [], {'files': []}
    identity = {'run_id':'existing', 'model_sha256':digest(model), 'candidate_pool_sha256':digest(pool)}
    for name, value in [('run_identity.json', identity), ('source_manifest.json', source),
                        ('ai_risk_requests.json', {'priority_ids':[]}), (prior_file, {'preserve':'original'})]:
        (root / name).write_text(json.dumps(value))
    before = (root / prior_file).read_bytes()
    monkeypatch.setattr(cli, 'ROOT', tmp_path)
    monkeypatch.setattr(cli, 'source_manifest', lambda: source)
    monkeypatch.setattr(cli, 'execution_bundle', lambda: {'model':model,'candidates':pool})
    monkeypatch.setattr(cli, 'run_image_preflight', lambda *args: pytest.fail('GPU preflight must not run'))
    with pytest.raises(ValueError, match='recovery'):
        cli.execute(root, 1, 60, 1, 0, 0)
    assert (root / prior_file).read_bytes() == before
