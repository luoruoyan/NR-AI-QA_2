# 调查展示与结论

BG-R067：历史组件边界下 Python helper 的 BG1/K=3872 与 native 的 BG2/K=3840 不一致；已知组件差异不等于确认产品缺陷，完整调度路径影响未建立。受限 BG 解码诊断缺少可公开依赖时显示不可用，真实候选保留 PENDING_REVIEW。

PUSCH 噪声：相同 IQ 的清洁/偏置输入产生 LLR 数值差异，受控检测说明检测机制而非发现产品 bug；有限样本不足以证明 BLER 相同或不同。本轮 P05 额外执行了配对检测，统计性能结论仍不扩大。

RV 单次传输移至测试契约：A=288/G=768/RV1 观察到 138 bit errors，独立速率匹配范围检查通过；缺少单次恢复保证，不能认定解码器故障。G=2400 的 RV1/RV2 覆盖不能替代该契约。HARQ 软合并 NOT_VERIFIED。

证据入口：[统一快照](../../data/replay/final_release/snapshot.json) · [案例证据](final_case_evidence.json) · [覆盖矩阵](final_coverage_matrix.json)。历史原始数组和服务器日志不公开；引用标识和 SHA-256 保留供核对。
