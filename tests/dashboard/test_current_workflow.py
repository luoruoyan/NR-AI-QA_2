from streamlit.testing.v1 import AppTest

PAGES = ['项目总览', '覆盖与测试规划', 'AI 辅助', '异常调查', '回归与质量门禁']


def test_five_pages_load_with_one_unified_navigation():
    app = AppTest.from_file('src/nr_ai_qa/dashboard/app.py', default_timeout=15).run()
    assert not app.exception
    assert app.sidebar.radio[0].options == PAGES
    for page in PAGES:
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception, page


def test_scenarios_are_separate_and_replay_is_explicit():
    app = AppTest.from_file('src/nr_ai_qa/dashboard/app.py', default_timeout=15).run()
    assert not app.exception
    assert app.sidebar.selectbox[0].options == ['BOTH', 'PUSCH', 'LDPC']
    for scenario in ('PUSCH', 'LDPC', 'BOTH'):
        app.sidebar.selectbox[0].set_value(scenario).run()
        assert not app.exception
    assert any('Replay' in item.value for item in app.info)


def test_single_run_cannot_show_other_run_investigation_or_aggregate_coverage():
    app = AppTest.from_file('src/nr_ai_qa/dashboard/app.py', default_timeout=15).run()
    app.sidebar.selectbox[0].set_value('LDPC').run()
    run = 'e2e-final-faults-20261130-r2'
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
    app.sidebar.selectbox[1].set_value('e2e-final-faults-20261130-r2').run()
    app.sidebar.selectbox[0].set_value('PUSCH').run()
    assert not app.exception
    assert app.sidebar.selectbox[1].value != 'e2e-final-faults-20261130-r2'


def test_coverage_page_offers_evidence_drilldown_for_each_scenario():
    app = AppTest.from_file('src/nr_ai_qa/dashboard/app.py', default_timeout=15).run()
    app.sidebar.radio[0].set_value('覆盖与测试规划').run()
    assert not app.exception
    labels = {item.label for item in app.selectbox}
    assert 'PUSCH：查看案例证据' in labels
    assert 'LDPC：查看案例证据' in labels


def test_coverage_page_offers_status_filter():
    app = AppTest.from_file('src/nr_ai_qa/dashboard/app.py', default_timeout=15).run()
    app.sidebar.radio[0].set_value('覆盖与测试规划').run()
    labels = {item.label for item in app.selectbox}
    assert 'PUSCH：案例状态' in labels
    assert 'LDPC：案例状态' in labels


def test_ai_page_offers_explicit_source_filter():
    app = AppTest.from_file('src/nr_ai_qa/dashboard/app.py', default_timeout=15).run()
    app.sidebar.radio[0].set_value('AI 辅助').run()
    source = next(item for item in app.selectbox if item.label == '模型来源')
    assert source.options == ['ALL', 'LIVE', 'RECORDED_REPLAY', 'MOCK']
    source.set_value('MOCK').run()
    assert not app.exception
