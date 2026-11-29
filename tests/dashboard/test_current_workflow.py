from streamlit.testing.v1 import AppTest


def test_current_dashboard_pages_load_without_exception():
    app=AppTest.from_file('src/nr_ai_qa/dashboard/app.py', default_timeout=15).run()
    assert not app.exception
    for page in ['覆盖与测试规划','AI 辅助','异常调查','回归与质量门禁','测试证据','运行环境']:
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception, page
