# LDPC 端到端工作记录

**当前状态：PARTIAL，尚未完成端到端 GPU 验收。** 此文件记录已经发生的工作，并不将历史 GPU 结果视为本轮结果。用户要求审核后再进行 Git 发布；本轮修改留在本地。

| 项目 | 当前状态与证据 |
| --- | --- |
| 需求与候选 | 复用现有 LDPC 模型，宿主生成 54 条候选；独立检查显示其中 4 条命中历史两个未合格三元目标。候选与预测收益不构成 GPU 覆盖。 |
| Live AI | 真正调用百炼 `qwen3.8-flash`。风险建议经逐条复核接受 RV1、BG-R067，拒绝没有证据引用的 RV2；BG-DECODER 诊断建议通过结构和实验目录校验。实际选择比较目前仅为 dry run。 |
| GPU 与额度 | 本轮新增授权 200 槽；**实际新 GPU 执行为 0，账本已用 0**。没有用旧的 66 节点回归或历史 33 个案例替代本轮结果。 |
| 宿主回归 | 当前源码执行的宿主测试 **353 passed、43 historical-evidence deselected**；日志与 JUnit 在服务器 `reports/ldpc_v1_1/host-e2e-continuation-20261130-r5/`。这些通过项不证明批次自动续跑已实现。 |
| 恢复 | 增加持久预算预留、原子 checkpoint、已有计划的盲目重启保护和 `resume-assess`；尚不能自动运行安全的剩余 batch，也未进行 GPU 受控中断验收。 |
| 回归 | 已登记的合成变更可生成绑定计划；隔离 Host 夹具验证待审候选排除、模拟审批绑定与 Oracle 约束。真实 BG-R067 仍待审，真实变更与 GPU 自适应回归尚未完成。 |
| Dashboard | 统一页面可离线显示本轮经过脱敏的 Live／Host 状态和 GPU 未执行状态。当前新增视图经 AppTest 检查；没有将它冒充本轮 Chromium／GPU 验收。 |
| BG 诊断 | 现有 `BG-DECODER` 所需的可选研究 GPU 模块不存在，已标记 `DIAGNOSTIC_UNAVAILABLE`；没有复制旧项目中的受限文件，也没有用其他测试冒充该实验。 |

本轮 Live 调用记录包括 11 次有元数据的尝试：6 次服务端响应、5 次传输失败；另有 1 次因原错误处理缺陷丢失调用元数据，无法确认其实际网络调用及用量，保守计入 12 次上限。已记录 token 为 66,864，不含那次未知用量。明细见 [AI 风险记录](03_ai_risk_analysis.md)。

宿主回归绑定的源码 manifest SHA-256 为 `af2a164f70ec4e8e643a54ac40cd74e9512d5a30ed97db68f1d9eca54f3802e5`；该哈希只绑定该宿主测试，**不是 GPU 验收结果**。本轮只读检查到 H20、驱动 `580.126.09`、固定 SDK commit `4f65f97c1d5f701ce911f7dda8f1b1f3f0c7693c` 和镜像 ID `sha256:fe79b31fe1703d6dbca78c72fa4463b0192804c97fb45f97d8ce740513affa24`；SDK tracked 工作树干净。

历史 LDPC 覆盖仍为 6/6、12/12、27/27、23/25、10/10；这不是当前源码的新资格结果。`BG-R067` 完整调度影响和 RV1 的 138 bit errors 仍未得到本轮 GPU 验证，不能解释为已确认产品缺陷。当前待完成事项见 [恢复状态](10_recovery.md) 和 [回归接入状态](09_adaptive_regression.md)。
