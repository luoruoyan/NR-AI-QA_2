import hashlib
import json
import pytest
from nr_ai_qa.dashboard.ldpc import load_e2e


def test_missing_or_tampered_e2e_snapshot_is_not_pass(tmp_path):
    with pytest.raises(OSError):
        load_e2e(tmp_path)
    (tmp_path/'snapshot.json').write_text('{}')
    (tmp_path/'snapshot.sha256').write_text('0' * 64)
    with pytest.raises(ValueError):
        load_e2e(tmp_path)


def test_live_and_gpu_not_executed_remain_distinct(tmp_path):
    data = {'schema_version':1, 'execution_source':'LIVE_AND_HOST', 'live_status':'PARTIALLY_ACCEPTED',
            'gpu_status':'NOT_EXECUTED', 'budget':{'limit':200,'used':0}, 'accepted_candidates':['RV1'],
            'rejected_candidates':['RV2'], 'diagnostic_status':'PLAN_ONLY'}
    raw=json.dumps(data).encode(); (tmp_path/'snapshot.json').write_bytes(raw)
    (tmp_path/'snapshot.sha256').write_text(hashlib.sha256(raw).hexdigest())
    assert load_e2e(tmp_path)['gpu_status'] == 'NOT_EXECUTED'
    data['gpu_status']='PASS'; raw=json.dumps(data).encode(); (tmp_path/'snapshot.json').write_bytes(raw)
    (tmp_path/'snapshot.sha256').write_text(hashlib.sha256(raw).hexdigest())
    with pytest.raises(ValueError):
        load_e2e(tmp_path)


def test_unified_coverage_page_renders_e2e_status_without_gpu():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file('src/nr_ai_qa/dashboard/app.py', default_timeout=15).run()
    app.sidebar.radio[0].set_value('覆盖与测试规划').run()
    assert not app.exception
    assert any('LDPC 测试域' in item.value for item in app.subheader)
    assert load_e2e()['gpu_status'] in {'NOT_EXECUTED', 'BLOCKED', 'EXECUTED'}


def test_preacceptance_message_is_historical_after_new_gpu_execution():
    from nr_ai_qa.dashboard.ldpc import preacceptance_message
    old = {'status': 'HOST_IMPLEMENTATION_PARTIAL'}
    label, message = preacceptance_message(old, {'gpu_status': 'EXECUTED'})
    assert '历史' in label
    assert '尚未进行新 GPU 验收' not in message
    label, message = preacceptance_message(old, {'gpu_status': 'NOT_EXECUTED'})
    assert '当前' in label
    assert '尚未进行新 GPU 验收' in message
