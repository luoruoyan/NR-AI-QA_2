# Dashboard 验收

现有五页 Streamlit 应用保留同一入口；最新离线快照加入原 66 节点审计、三个新 PUSCH 资格案例、三帧顺序与新进程对照、LLR 重放、BG 规范边界和 AI 跟进。噪声调查的 `统计方法与证据` 展开区可查看 `current_diagnostics`；原始历史结果不被覆盖。回归页面的 PUSCH 运行表包含新案例的 Core Runtime 状态。正式工作流准入失败保留在来源详情中，未显示为 PASS。

Chromium 在 1440×900、1280×800、390×844 下检查了五页、场景切换、需求热图点击、参数对选择、三元切片和 AI 动画；见 `browser_run.json` 与 `screenshots/`。另外实际打开噪声调查的三个样本和统计证据展开区，确认当前诊断记录可见，截图为 `screenshots/noise_detail.png`。一次参数组合控件在重绘时超时，单独重跑同一浏览器检查后通过。

限制：为保持 GPU 冻结源码身份，本轮未改写受保护的 Dashboard 程序；新增内容复用既有表格和证据展开区。现有页面的部分历史说明和正式三层 Gate 展示仍不构成完整的新调查文章式 UI，不能将本次浏览器渲染等同于全部交互与设计要求完成。

后续 Live 反馈完成情况已写入现有调查跟进卡片，三个案例的限定范围门禁写入 PUSCH 回归表及来源详情；这些数据不会将完整回归门禁标为通过。重启后使用 Chromium 实测跟进卡片可见，截图为 `screenshots/live_feedback_closeout.png` 和 `screenshots/scoped_gate.png`。
