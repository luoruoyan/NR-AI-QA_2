# 浏览器验收

最终 Streamlit 1.51.0 在本机 127.0.0.1:8502；`/_stcore/health` 返回 `ok`。Chromium/Playwright 在阻断所有非本机请求时打开五页，保存 1440×900 截图，检查 1280×800 和 390×844 页面横向溢出。无捕获的页面异常或 console error。

验证了 PUSCH / LDPC 切换、两场景参数对选择、点击需求热图更新需求、点击组合热图、LDPC 三元图切片和点击、动画播放/暂停/单步/复位。案例明细及全部移动端复杂交互未逐格穷尽，本次不宣称覆盖所有交互；详情见 [机器记录](dashboard_acceptance.json)。

重构前后：[总览前](screenshots/overview_before.png) / [总览后](screenshots/overview_after.png) · [覆盖前](screenshots/coverage_before.png) / [覆盖后](screenshots/coverage_after.png) · [AI 前](screenshots/ai_before.png) / [AI 后](screenshots/ai_after.png) · [调查前](screenshots/investigation_before.png) / [调查后](screenshots/investigation_after.png) · [回归前](screenshots/regression_before.png) / [回归后](screenshots/regression_after.png)。截图均来自实际本机渲染。

独立暂存区副本未包含 reports/、未注入 API Key，在阻断浏览器外网请求下五页实际渲染，Dashboard 相关 30 项测试通过。此验证使用服务器现有 Python 依赖目录，不能替代在全新机器上安装依赖的联网测试。
