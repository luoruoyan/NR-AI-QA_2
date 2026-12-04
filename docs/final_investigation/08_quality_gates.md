# 质量门禁

当前源码下 66 个 pytest 节点均通过，但节点日志未提供全部独立逐案例 Oracle/Evidence 资格记录。基于这些真实节点结果，调用现有 `nr_ai_qa.regression.comparison.quality_verdicts` 进行保守预检，返回 CURRENT_RUN `BLOCKED`、DIFFERENTIAL `INCOMPARABLE`、CHANGE_QUALIFICATION `NOT_ASSESSED`；比较输入没有可资格基线，且当前门禁被阻塞，因此现有引擎将差分输出为 INCOMPARABLE。机器结果及原因见 `quality_gates.json`。

这不是完整正式 Regression Workflow Gate：正式流程需要逐案例资格、变更影响与不可变审批/计划绑定，尚未完成。Dashboard 对正式三层门禁继续显示 NOT_ASSESSED；不要将预检当作正式放行，也不能用历史门禁替代。
