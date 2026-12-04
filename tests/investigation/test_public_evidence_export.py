import hashlib
import json
from pathlib import Path
from importlib.util import module_from_spec, spec_from_file_location

ROOT = Path(__file__).resolve().parents[2]
spec = spec_from_file_location('evidence_export', ROOT / 'scripts/export_investigation_evidence.py')
module = module_from_spec(spec)
spec.loader.exec_module(module)


def test_redaction_does_not_expose_private_inputs_or_absolute_paths():
    assert module.redact({'api_key': 'secret', 'raw_response': 'sensitive', 'path': '/root/private/x', 'value': 4}) == {
        'api_key': '[REDACTED]', 'raw_response': '[PRIVATE]', 'path': '[PRIVATE_SERVER_PATH]', 'value': 4}


def test_public_manifest_hashes_and_current_experiment_records():
    base = ROOT / 'evidence/investigations'
    manifest = json.loads((base / 'evidence_manifest.json').read_text())
    entries = {x['artifact']: x for x in manifest['artifacts']}
    for name, entry in entries.items():
        assert hashlib.sha256((base / name).read_bytes()).hexdigest() == entry['public_sha256']
    bg = json.loads((base / 'ldpc_bg_boundary/scan_and_decoder_results.json').read_text())
    assert len(bg['boundary_records']) == 9
    order = json.loads((base / 'pusch_noise/order_control_results.json').read_text())
    replay = json.loads((base / 'pusch_noise/llr_replay_results.json').read_text())
    assert len(order['records']) == 3 and len(replay['records']) == 9
    assert replay['synthetic_scaling'] == 'APPROXIMATE_EQUIVALENCE_ONLY'
    assert 'ai_followup/validated_feedback.json' in entries
