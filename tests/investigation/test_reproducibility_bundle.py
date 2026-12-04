import json
from pathlib import Path

from scripts.verify_reproducibility_evidence import verify_bundle, redact_text

ROOT = Path(__file__).resolve().parents[2]


def test_redaction_removes_credentials_and_server_details():
    text = 'Authorization: Bearer abc123-secret-value\n/root/alice/log.txt\n/workspace/private/log.txt\nname@example.com\nhostname="private-machine"\n'
    result, count = redact_text(text)
    assert count >= 5
    assert 'abc123-secret-value' not in result
    assert '/root/alice' not in result
    assert '/workspace/private' not in result
    assert 'name@example.com' not in result
    assert 'private-machine' not in result


def test_published_bundle_verifies_arrays_and_logged_results():
    result = verify_bundle(ROOT)
    assert result['arrays_verified'] == 103
    assert result['logs_verified'] == 141
    assert result['junit_nodes_verified'] == 66
    assert result['coverage_pusch_cases_verified'] == 51
    assert result['coverage_ldpc_cases_verified'] == 31
    assert result['coverage_case_records_verified'] == 82
    assert result['llr_replay_cases_verified'] == 9
    assert result['noise_order_observations_verified'] == 15
    assert result['bg_points_verified'] == 9
    assert result['ai_records_verified'] == 10
    assert result['failures'] == []


def test_unrecorded_context_is_not_fabricated():
    path = ROOT / 'evidence/reproducibility/ai/noise_initial_advice.json'
    data = json.loads(path.read_text())
    assert data['request_context_status'] == 'NOT_RECORDED'
    assert data['request_context'] is None
    assert data['model_response'] is not None


def test_dashboard_bundle_lookup_rejects_unknown_and_tampered_paths(tmp_path):
    from nr_ai_qa.dashboard.investigation_views import bundle_artifact_bytes, noise_array_relative
    assert noise_array_relative('noise-live-redesign-20261203-r1', {'index': 1}) is None
    assert noise_array_relative('noise-live-redesign-20261203-r1', {'index': 0}).endswith('controlled_fault_frame.npz')
    assert noise_array_relative('pusch-order-process-20261204-r1', {'job_id': '../private'}) is None
    assert bundle_artifact_bytes('../private', ROOT) is None
    assert bundle_artifact_bytes('arrays/ldpc_bg_boundary/scan_and_decoder.npz', ROOT)
    bundle = tmp_path / 'evidence/reproducibility'
    bundle.mkdir(parents=True)
    (bundle / 'bad.txt').write_text('tampered')
    (bundle / 'manifest.json').write_text(json.dumps({'artifacts':[{'public_path':'bad.txt','public_sha256':'0'*64}]}))
    assert bundle_artifact_bytes('bad.txt', tmp_path) is None


def test_dashboard_log_lookup_follows_recorded_job_only():
    from nr_ai_qa.dashboard.investigation_views import bundle_artifact_bytes, noise_log_relative
    relative = noise_log_relative('pusch-order-process-20261204-r1', {'job_id':'22-reverse'})
    assert relative == 'logs/pusch_noise/order_controls/22-reverse.txt'
    assert bundle_artifact_bytes(relative, ROOT)
    assert noise_log_relative('pusch-order-process-20261204-r1', {'job_id':'../../secret'}) is None


def test_offline_verifier_reports_missing_bundle_files_without_reading_them(tmp_path):
    directory = tmp_path / 'evidence/reproducibility'
    directory.mkdir(parents=True)
    directory.joinpath('manifest.json').write_text(json.dumps({'artifacts':[{'kind':'ORIGINAL_ARRAY','public_path':'missing.npz','public_sha256':'0'*64}]}))
    result = verify_bundle(tmp_path)
    assert result['failures'] == ['missing.npz']
    assert result['llr_replay_cases_verified'] == 0


def test_offline_verifier_does_not_read_paths_outside_bundle(tmp_path):
    import hashlib
    directory = tmp_path / 'evidence/reproducibility'
    directory.mkdir(parents=True)
    (tmp_path / 'evidence/private.txt').write_text('private')
    digest=hashlib.sha256(b'private').hexdigest()
    directory.joinpath('manifest.json').write_text(json.dumps({'artifacts':[{'kind':'SANITIZED_LOG','public_path':'../private.txt','public_sha256':digest}]}))
    result = verify_bundle(tmp_path)
    assert result['failures'] == ['../private.txt']


def test_coverage_bundle_lookup_requires_exact_scenario_run_and_case():
    from nr_ai_qa.dashboard.investigation_views import coverage_bundle_relative, bundle_artifact_bytes
    p = coverage_bundle_relative('PUSCH', 'pusch-full-coverage-20261203-final', 'V21-2WAY-000', 'ORIGINAL_COVERAGE_ARRAY', ROOT)
    assert p and bundle_artifact_bytes(p, ROOT)
    assert coverage_bundle_relative('LDPC', 'pusch-full-coverage-20261203-final', 'V21-2WAY-000', 'ORIGINAL_COVERAGE_ARRAY', ROOT) is None
    assert coverage_bundle_relative('PUSCH', 'wrong-run', 'V21-2WAY-000', 'ORIGINAL_COVERAGE_ARRAY', ROOT) is None
