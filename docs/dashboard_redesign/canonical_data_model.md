# 统一证据与统计模型

唯一公开数据源 `data/replay/final_release/snapshot.json` 经相邻 SHA-256 检验后加载。各场景独立保存需求、义务、案例、实际结果和原始证据 ID；页面以明确的需求 ID、义务 evidence_id 和 case evidence_id 连接。无法连接时显示 UNLINKED_EVIDENCE，不以名称推断通过。

Current Observed、Current Qualified、Historical Research 三个范围互不合并；单个运行未提供完整分母时不把跨批次总覆盖套到单批次。PUSCH / LDPC 分母独立。同一案例重复运行不是新的唯一案例；pytest 节点、GPU 预算槽、受控故障路径和传输块不互相替换。

证据入口：[统一快照](../../data/replay/final_release/snapshot.json) · [案例证据](final_case_evidence.json) · [覆盖矩阵](final_coverage_matrix.json)。历史原始数组和服务器日志不公开；引用标识和 SHA-256 保留供核对。
