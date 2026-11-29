# Dashboard

统一 Dashboard 的项目总览并排显示 PUSCH 和 LDPC，“覆盖与测试规划”同一页面展示两个测试域及 LDPC 详细证据。历史 GPU 快照和当前工程状态快照分别保留哈希及来源，不合并或重复计算分母。当前状态明示尚未执行新 GPU、两项缺口及其候选、RV 调查、已证明检测与不可估计误报、待审回归、AI 来源和三层门禁。无快照时显示 `DATA_MISSING`。离线 Replay 不需要 GPU 或模型凭据。

本机 Streamlit 健康检查为 `ok`，Chromium 实际渲染了 V1.1 预验收提示和 V1 历史视图。[页面截图](dashboard.png)。
