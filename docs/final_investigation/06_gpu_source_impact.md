# 来源影响

当前来源同时修改 Dashboard 和 Investigation 工作流，不能按纯 Dashboard 修改判定。PUSCH/LDPC 冻结运行的 GPU 结果保持原始身份；新 Source Manifest、逐文件哈希和差异见 `source_requalification.json`。静态搜索发现 LDPC 工作流会引用 `nr_ai_qa.dashboard.ldpc`，动态与传递依赖尚未完成独立复核。

按照正式入口指定的 `linux/amd64` 平台检查，平台镜像 ID 与要求一致；先前无平台检查得到的是镜像索引 ID，不能当成平台镜像不匹配。来源影响、预算和完整回归仍待闭环，状态为 REQUALIFICATION_BLOCKED。
