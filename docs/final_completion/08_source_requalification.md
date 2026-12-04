# 来源再资格

原 66 节点及本轮三个新资格案例均绑定 `db19381efe6178b7f4a49fac3ddb0803a3d425c40f297db1b33c1cd3fb8eaf43`。新案例的正式批次完成 Core Runtime 资格；原 66 节点逐案例证据不因新案例自动修复。

真实 Git 变更从 main 到已提交调查分支的影响分析通过现有 `impact_from_git` 执行，结果 `IMPACT_REVIEW_REQUIRED`：多项文件不在现有影响映射中。正式 Workflow 使用完整 commit SHA 实际尝试准入，返回 PLAN_BLOCKED；完整明细见 `qa_source_impact_actual.json`。这次工作树中新增的未提交文件不包含在该 Git 差分中。不能仅凭文件名声称 Dashboard 与全部 GPU 依赖隔离，也不能以忽略来源哈希解除旧资格。
