# PUSCH 证据修复与资格

此前 DMRS pytest 缺逐案例结果；没有推测补造。新的 `scientific-pusch-20261202-r4` 使用冻结计划在 H20 实际执行 P01、P02、P04 和 P05，分别记录原始案例、输入、Oracle、probe 和来源。P01/P02/P04 为 PASS；P05 是受控噪声注入的 EXPECTED_DETECTION。四个案例及批次通过 Core Runtime 资格；详见 [脱敏资格摘要](pusch_runtime_qualification.json)。旧批次未升级。

根据登记案例的实际参数、原始输入和独立检查交集，投影并独立审计四条义务：ULSCH-TB-RECOVERY、IO-FUSED-SEPARABLE、DMRS-SCRAMBLING-ID-42、F02-NOISE-VARIANCE-BIAS。当前覆盖为 Rule 2/13、Parameter 1/19、Pairwise 0/60、Three-way 0/18、Fault 1/4。其余仍未资格化，历史覆盖独立显示。

一次运行前暴露两个真实工程问题：SDK 本地符号链接导致清单拒绝访问，以及批次意外依赖缺失的历史覆盖报告。实现限定 SDK 固定根路径、commit 和 tracked clean 验证；批次基于既有冻结计划构建执行器。没有修改 SDK 或放松 Oracle/核心来源政策。失败尝试已保守计入预算。

证据入口：[统一快照](../../data/replay/final_release/snapshot.json) · [案例证据](final_case_evidence.json) · [覆盖矩阵](final_coverage_matrix.json)。历史原始数组和服务器日志不公开；引用标识和 SHA-256 保留供核对。
