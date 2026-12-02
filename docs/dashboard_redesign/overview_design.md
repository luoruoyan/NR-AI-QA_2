# 总览

首屏给出需求→风险与选例→GPU→独立检查→调查与回归流程。场景双栏展示各自的唯一案例与结果分布。运行环境来自已记录环境清单：H20、CC 9.0、driver 580.126.09、toolkit 13.3、CuPy runtime 13.2、容器 Python 3.12.3、pyAerial 2026.2+build.1。驱动 API、toolkit 和运行时分别保留；环境与核心库哈希可展开核对。

结果用独立 PASS、EXPECTED_DETECTION、INCONCLUSIVE、KNOWN_COMPONENT_DISCREPANCY 展示；不同状态不合成通过率。

证据入口：[统一快照](../../data/replay/final_release/snapshot.json) · [案例证据](final_case_evidence.json) · [覆盖矩阵](final_coverage_matrix.json)。历史原始数组和服务器日志不公开；引用标识和 SHA-256 保留供核对。
