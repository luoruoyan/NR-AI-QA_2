# 实际调查数据与证据

这里按调查对象整理本项目已经运行的实验。JSON 是基于实际运行文件生成的脱敏投影，保留输入配置、运行 ID、测量值与来源哈希；不是新实验，也不因公开而改变资格。每个文件的原文件和公开文件 SHA-256 见 [证据清单](evidence_manifest.json)。原始资料仍保留在服务器；经授权公开的合成实验数组、脱敏日志和已记录的 Live 内容见 [原始数据复核包](../reproducibility/README.md)。

## PUSCH：噪声与 LLR 调查

| 实验 | 实际执行内容 | 具体文件 |
| --- | --- | --- |
| 历史配对统计 | 64 对；clean 失败 / biased 通过 3 对，反向 0 对 | [统计结果](pusch_noise/historical_pair_statistics.json) |
| 受控故障 | 20 dB 环境下 8 对；偏置注入到均衡器噪声输入 | [计划](pusch_noise/controlled_fault_plan.json) · [执行](pusch_noise/controlled_fault_execution.json) · [逐帧结果](pusch_noise/controlled_fault_results.json) |
| 三帧复现 | 针对样本 22、24、42，clean → biased → clean repeat | [计划与配置](pusch_noise/reproduction_plan.json) · [执行](pusch_noise/reproduction_execution.json) · [逐帧结果](pusch_noise/reproduction_results.json) |
| 顺序与进程对照 | biased → clean → biased repeat，以及独立进程 clean-only / biased-only | [计划与配置](pusch_noise/order_and_process_plan.json) · [顺序结果](pusch_noise/order_control_results.json) · [进程结果](pusch_noise/process_control_results.json) |
| LLR Decoder 回放 | 对三个样本分别回放 clean、biased、近似缩放 clean | [计划](pusch_noise/llr_replay_plan.json) · [九次结果](pusch_noise/llr_replay_results.json) · [数值分析](pusch_noise/llr_numerical_analysis.json) |

偏置为均衡器噪声估计输入的 +36 dB，不是向 IQ 增加 36 dB AWGN。LLR 缩放为近似等效，三个样本是针对异常选取的诊断样本，不能用于推断总体性能；历史 payload 哈希未保存。根因仍为 INCONCLUSIVE。

## LDPC：BG 组件边界调查

[扫描计划](ldpc_bg_boundary/experiment_plan.json) · [执行记录](ldpc_bg_boundary/execution_record.json) · [九点与单点 Decoder 原始结果投影](ldpc_bg_boundary/scan_and_decoder_results.json) · [边界分析](ldpc_bg_boundary/boundary_analysis.json) · [Decoder / Wrapper 分析](ldpc_bg_boundary/decoder_wrapper_analysis.json)

九个组件点中四点出现 helper 与 native 几何差异；native BG 根据输出长度和独立几何推断。单点 Decoder 对照为 CRC 0、payload 0 bit errors。完整 parity 和调度路径影响均未建立，不能作为确认的产品缺陷。

## Live AI：建议、校验和后续

[初始噪声建议](ai_followup/noise_initial_advice.json) · [重设计建议](ai_followup/noise_redesign.json) · [实验反馈](ai_followup/noise_experiment_feedback.json) · [复现反馈](ai_followup/noise_reproduction_feedback.json) · [BG 反馈](ai_followup/bg_boundary_feedback.json) · [格式拒绝](ai_followup/feedback_format_rejection.json) · [预算拒绝](ai_followup/feedback_budget_rejection.json) · [事实复核](ai_followup/feedback_fact_review.json) · [限定范围内通过的反馈](ai_followup/validated_feedback.json) · [结果](ai_followup/feedback_outcome.json) · [跟进队列](ai_followup/followup_queue.json)

建议通过校验、建议被执行、替代实验执行及对现有结果的反馈是不同状态；队列保留阻塞原因和下一步。部分已记录的模型上下文和模型回复经脱敏后公开在 [Live 记录](../reproducibility/ai/)；未保存的完整 HTTP 请求不能恢复，详情见复核包说明。

## 回归与质量门禁

[节点清单](regression/node_inventory.json) · [逐案缺口](regression/qualification_gaps.json) · [回归资格范围](regression/regression_qualification.json) · [正式流程状态](regression/formal_gate_status.json) · [限定范围门禁](regression/scoped_gate_result.json)

66 个 pytest 节点通过并不自动证明所有 GPU 案例具备完整逐案资格；限定范围门禁只适用于其记录的三个 PUSCH 案例。产品差分无可比基线，产品变更资格未评估。公开结果保留原执行源码身份，不自动升级为当前展示代码的 GPU 资格。
