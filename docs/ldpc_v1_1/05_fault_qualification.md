# Fault qualification

V1 10/10 表示在声明的 10 个受控故障目标上，各有一组实际 clean 与 injected 测量达到预设检测条件。八类新目标包括 TB CRC、CB CRC、RV mismatch、LLR sign、LLR zero、filler、CB reorder 和 scrambling mismatch；另有两个既有控制。原始记录和数组在服务器保存，公开快照不含 NPZ。

每类只有一个 clean control，不构成独立 clean-vs-clean 误报实验。`FALSE_POSITIVE_RATE_ESTIMATED=NOT_ESTIMABLE`。Scrambling mismatch 使用真实 SDK 的不同收发 cinit 和 de-rate 输出差异，独立参考覆盖未扰码速率匹配与 payload/CRC，结论为 `LIMITED_SCRAMBLING_CHECK`。
