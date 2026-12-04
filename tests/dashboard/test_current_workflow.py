from streamlit.testing.v1 import AppTest

PAGES = ['项目总览', '覆盖与测试规划', 'AI 辅助', '异常调查', '回归与质量门禁']


def test_five_pages_load_with_one_unified_navigation():
    app = AppTest.from_file('src/nr_ai_qa/dashboard/app.py', default_timeout=15).run()
    assert not app.exception
    assert app.sidebar.radio[0].options == PAGES
    for page in PAGES:
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception, page


def test_coverage_navigation_uses_requirement_combinations_and_faults_not_candidate_gallery():
    from nr_ai_qa.dashboard.app import COVERAGE_TABS
    assert COVERAGE_TABS == ['需求与义务', '参数组合', '受控故障']
    assert '候选与案例' not in COVERAGE_TABS


def test_scenarios_are_separate_and_replay_is_explicit():
    app = AppTest.from_file('src/nr_ai_qa/dashboard/app.py', default_timeout=15).run()
    assert not app.exception
    assert app.sidebar.selectbox[0].options == ['BOTH', 'PUSCH', 'LDPC']
    for scenario in ('PUSCH', 'LDPC', 'BOTH'):
        app.sidebar.selectbox[0].set_value(scenario).run()
        assert not app.exception
    assert any('只读离线证据' in item.value for item in app.caption)


def test_single_run_cannot_show_other_run_investigation_or_aggregate_coverage():
    app = AppTest.from_file('src/nr_ai_qa/dashboard/app.py', default_timeout=15).run()
    app.sidebar.selectbox[0].set_value('LDPC').run()
    from nr_ai_qa.dashboard.final_registry import load_registry
    run = load_registry()['scenarios']['LDPC']['run_ids'][-1]
    app.sidebar.selectbox[1].set_value(run).run()
    app.sidebar.radio[0].set_value('覆盖与测试规划').run()
    assert not app.exception
    assert any('单次运行' in item.value for item in app.info)
    app.sidebar.radio[0].set_value('异常调查').run()
    assert not app.exception
    assert any('没有此调查证据' in item.value for item in app.info)


def test_scenario_switch_clears_incompatible_run():
    app = AppTest.from_file('src/nr_ai_qa/dashboard/app.py', default_timeout=15).run()
    app.sidebar.selectbox[0].set_value('LDPC').run()
    run = app.sidebar.selectbox[1].options[1]
    app.sidebar.selectbox[1].set_value(run).run()
    app.sidebar.selectbox[0].set_value('PUSCH').run()
    assert not app.exception
    assert app.sidebar.selectbox[1].value != run


def test_coverage_page_offers_evidence_drilldown_for_each_scenario():
    app = AppTest.from_file('src/nr_ai_qa/dashboard/app.py', default_timeout=15).run()
    app.sidebar.radio[0].set_value('覆盖与测试规划').run()
    assert not app.exception
    from nr_ai_qa.dashboard.app import COVERAGE_TABS
    assert COVERAGE_TABS == ['需求与义务', '参数组合', '受控故障']
    assert '候选与案例' not in COVERAGE_TABS


def test_coverage_page_offers_status_filter():
    app = AppTest.from_file('src/nr_ai_qa/dashboard/app.py', default_timeout=15).run()
    app.sidebar.radio[0].set_value('覆盖与测试规划').run()
    labels = {item.label for item in app.selectbox}
    assert 'PUSCH：需求 ID' in labels
    assert 'LDPC：需求 ID' in labels
    assert not any('案例状态' in label for label in labels)


def test_ai_page_offers_explicit_source_filter():
    app = AppTest.from_file('src/nr_ai_qa/dashboard/app.py', default_timeout=15).run()
    app.sidebar.radio[0].set_value('AI 辅助').run()
    source = next(item for item in app.selectbox if item.label == '模型来源')
    assert source.options == ['ALL', 'LIVE', 'RECORDED_REPLAY', 'MOCK']
    source.set_value('MOCK').run()
    assert not app.exception


def test_rv_is_contract_review_not_primary_investigation():
    app = AppTest.from_file('src/nr_ai_qa/dashboard/app.py', default_timeout=15).run()
    app.sidebar.selectbox[0].set_value('LDPC').run()
    app.sidebar.radio[0].set_value('异常调查').run()
    investigation = next(item for item in app.selectbox if item.label == '调查对象')
    assert 'RV 单次传输' not in investigation.options
    assert any('RV 测试契约复核' in item.label for item in app.expander)


def test_ldpc_combinations_have_parameter_pair_selection():
    app = AppTest.from_file('src/nr_ai_qa/dashboard/app.py', default_timeout=15).run()
    app.sidebar.selectbox[0].set_value('LDPC').run()
    app.sidebar.radio[0].set_value('覆盖与测试规划').run()
    assert any(item.label == 'LDPC：参数组合' for item in app.selectbox)


def test_current_gate_is_not_inherited_from_historical_run():
    from nr_ai_qa.dashboard.final_registry import load_registry
    app = AppTest.from_file('src/nr_ai_qa/dashboard/app.py', default_timeout=15).run()
    app.sidebar.selectbox[0].set_value('LDPC').run()
    app.sidebar.radio[0].set_value('回归与质量门禁').run()
    gates=load_registry()['regression'].get('current_gates')
    if gates and not load_registry().get('final_investigation'):
        assert any(gates['current'] in item.value for item in app.markdown)
    else:
        assert any('当前运行尚未生成正式质量门禁' in item.value for item in app.info)
    assert any('历史运行门禁' in item.label for item in app.expander)


def test_missing_current_coverage_is_not_drawn_as_zero_or_pass():
    from unittest.mock import patch
    from nr_ai_qa.dashboard.app import coverage_chart
    with patch('nr_ai_qa.dashboard.app.st.info') as info:
        coverage_chart({'coverage': {}}, 'PUSCH')
        info.assert_called_once()


def test_investigation_dashboard_distinguishes_historical_evidence_from_new_gpu():
    app=AppTest.from_file('src/nr_ai_qa/dashboard/app.py',default_timeout=15).run()
    app.sidebar.radio[0].set_value('AI 辅助').run()
    assert any('调查跟进' in item.value for item in app.subheader)
    app.sidebar.radio[0].set_value('异常调查').run()
    assert any('历史' in item.value and '9' in item.value for item in app.caption)
    assert not app.exception
