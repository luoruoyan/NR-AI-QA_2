# Regression bank

`ldpc/bank.py` 从已核对的 BG-R067 实际证据构造 revision 1 的 `LDPC-BG-BOUNDARY`。原始证据、输入、计划与核心来源重新核查后为 `EVIDENCE_QUALIFIED`，真实审核状态仍为 `PENDING_REVIEW`。

本模块复用 `regression.review_store` 的不可变审核记录和 `regression.selector.approved_candidates` 的范围、revision、digest 与 Oracle 检查。隔离宿主测试演示待审核项无法选择、测试审核后可冻结计划、revision 或类别改变时拒绝，以及待审核项在 GPU preflight 前阻止正式执行。`ldpc.cli execute --approved-regression` 是已批准路径；没有实际批准记录时会拒绝。显式人工审核命令需 reviewer、reason、decision，并写入现有 review store，本次没有执行审核。

该真实候选仍是组件差异监控，不能解释成产品缺陷修复验证。其他 LDPC 类型尚未形成完整持久化 bank。
