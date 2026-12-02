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
    app.sidebar.radio[0].set_value('覆盖与测试规划').run()
    assert not app.exception
    from nr_ai_qa.dashboard.final_registry import load_registry
    if load_registry()['scenarios']['LDPC']['current_source_qualification'] == 'REQUALIFICATION_REQUIRED':
        assert any('待复验' in element.value for element in app.warning)
    else:
        assert not any('待复验' in element.value for element in app.warning)


def test_dashboard_describes_one_ldpc_workflow_without_version_split():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file('src/nr_ai_qa/dashboard/app.py', default_timeout=15).run()
    app.sidebar.radio[0].set_value('覆盖与测试规划').run()
    assert not app.exception
    assert any('PUSCH 测试域' in item.value for item in app.subheader)
    assert any('LDPC 测试域' in item.value for item in app.subheader)
    assert not any('V1.1' in item.value for item in app.subheader)


def test_overview_displays_both_test_domains_without_separate_ldpc_navigation():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file('src/nr_ai_qa/dashboard/app.py', default_timeout=15).run()
    assert not app.exception
    assert 'LDPC QA' not in app.sidebar.radio[0].options
    assert any('PUSCH' in item.value for item in app.subheader)
    assert any('LDPC' in item.value for item in app.subheader)
    # The overview uses charts rather than forcing coverage tables into the first screen.
    assert len(app.dataframe) == 0
    assert any('不计为合格覆盖' in item.value for item in app.caption)
