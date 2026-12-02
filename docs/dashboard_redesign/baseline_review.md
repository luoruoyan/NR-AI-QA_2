# 原界面视觉与证据审计

审计方式：当前工作区 Streamlit 1.51.0 在本地 8502 启动；Chromium 1440×900 实际切换五页。8501 未监听。以下截图是修改前真实页面。

| 页面 | 修改前截图 | 已确认问题 | 改善与验证 |
|---|---|---|---|
| 项目总览 | [overview_before](screenshots/overview_before.png) | 文字流程弱，PUSCH 目前没有合格覆盖矩阵，环境占据首屏，两个场景缺少对照 | 建立流程和范围说明，分别标注当前与历史；检查首屏截图与口径 |
| 覆盖与测试规划 | [coverage_before](screenshots/coverage_before.png) | 默认先显示 PUSCH 数据缺失；需求/组合的信息联系弱，细节过度依赖表格 | 将需求和真实案例通过明确 ID 映射，按来源范围过滤；测试未链接证据不提升资格 |
| AI 辅助 | [ai_before](screenshots/ai_before.png) | 动画横向滚动，Live 模式和特定案例联系不够突出，首屏以调用表为主 | 数据驱动的节点状态和案例决策叙述，保留播放控制；浏览器检查交互 |
| 异常调查 | [investigation_before](screenshots/investigation_before.png) | BG 初始测量及对照主要呈现为宽表，技术结论不足 | 显示实际测量、对照图、局限和来源；RV 单次传输继续归契约复核 |
| 回归与质量门禁 | [regression_before](screenshots/regression_before.png) | 三层门禁合在提示文字内；资产、流程、缺失证据不易比较 | 分别显示状态与原因，待审资产不变；测试未知状态不会通过 |

原服务、历史截图和原始报告未删除。没有发现的外键必须显示 UNLINKED_EVIDENCE；不能从案例名称推断通过。
