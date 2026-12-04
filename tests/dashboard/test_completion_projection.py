import hashlib
from scripts.project_final_completion import merge_diagnostics, write_snapshot


def test_projection_preserves_historical_results_and_marks_new_scope():
    data = {'final_investigation': {'noise_reversals': [{'index': 22, 'clean_bit_errors': 4}],
                                    'followup': {'OPEN_INVESTIGATIONS': []}},
            'investigations': {'noise': {'statistical': {'paired_statistics': {'samples': 64}}}}}
    summary = {'samples': [{'index': 22, 'reverse_errors': [0, 3, 0],
                            'isolated_clean_errors': 3, 'isolated_biased_errors': 0,
                            'llr_replay_scaled_errors': 0}], 'run_id': 'run-1',
               'qualification': 'SCOPED_ARRAYS_RECHECKED'}
    merge_diagnostics(data, summary)
    row = data['final_investigation']['noise_reversals'][0]
    assert row['clean_bit_errors'] == 4
    assert row['current_reverse_errors'] == [0, 3, 0]
    assert data['investigations']['noise']['statistical']['paired_statistics']['samples'] == 64
    assert data['investigations']['noise']['statistical']['current_diagnostics']['qualification'] == 'SCOPED_ARRAYS_RECHECKED'


def test_snapshot_digest_file_contains_only_expected_digest(tmp_path):
    path = tmp_path / 'snapshot.json'
    write_snapshot(path, {'value': 1})
    assert (tmp_path / 'snapshot.sha256').read_text().strip() == hashlib.sha256(path.read_bytes()).hexdigest()
