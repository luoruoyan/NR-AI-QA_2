import json
import hashlib
import pytest
from nr_ai_qa.dashboard.ldpc import load_ldpc


def test_missing_and_corrupt_snapshots_do_not_qualify(tmp_path):
    with pytest.raises(OSError):
        load_ldpc(tmp_path)
    (tmp_path / 'snapshot.json').write_text('{}')
    (tmp_path / 'snapshot.sha256').write_text('0' * 64)
    with pytest.raises(ValueError):
        load_ldpc(tmp_path)


def test_offline_snapshot_source_is_explicit(tmp_path):
    data = {'schema_version': 1, 'execution_source': 'REPLAY', 'coverage': {}, 'cases': []}
    raw = json.dumps(data).encode()
    (tmp_path / 'snapshot.json').write_bytes(raw)
    (tmp_path / 'snapshot.sha256').write_text(hashlib.sha256(raw).hexdigest())
    assert load_ldpc(tmp_path)['execution_source'] == 'REPLAY'


def test_dashboard_ldpc_replay_page_renders_and_reports_source_difference():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file('src/nr_ai_qa/dashboard/app.py', default_timeout=15).run()
    app.sidebar.radio[0].set_value('LDPC QA').run()
    assert not app.exception
    if load_ldpc().get('current_source_qualification', {}).get('status') == 'GPU_REQUALIFICATION_REQUIRED':
        assert any('待复验' in element.value for element in app.warning)
    else:
        assert not any('待复验' in element.value for element in app.warning)
