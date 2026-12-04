# 三案例演示范围的门禁

为便于按较小范围检查项目，复用现有 Gate Engine，对当前源码新运行中的 P01-GOLDEN、P04-DMRS、P04-SISO 三个案例重新读取原始案例结果并调用现有案例资格器；Core Runtime、源码与冻结计划也已检查。此限定范围计算得到：

| 检查 | 结果 | 含义 |
| --- | --- | --- |
| 当前运行 | PASS | 三个选定 PUSCH 案例的独立 Oracle、证据和 Core Runtime 在该运行范围内通过 |
| 差分 | NO_BASELINE | 没有合格的产品变更前基线，不构成失败 |
| 产品变更资格 | NOT_ASSESSED | 本次没有可核验的 NVIDIA 产品变更 |

这是 `SCOPED_ENGINE_DECISION_NOT_FULL_REGRESSION_WORKFLOW`：它不覆盖全部 PUSCH/LDPC 测试，不替代原 66 节点的缺失原始案例证据，也不将旧来源的 LDPC 证据自动升级为当前源码资格。完整工作流的准入结果依旧为 IMPACT_REVIEW_REQUIRED。机器记录见 `scoped_demonstration_gate.json`。
