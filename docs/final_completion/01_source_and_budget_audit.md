# 来源和预算

审计起点为 `b9c100a0d75b870ce141bf1b55981e5527859625`，正式远端是 `luoruoyan/NR-AI-QA_2`。当前受保护的执行源码清单 SHA-256 为 `db19381efe6178b7f4a49fac3ddb0803a3d425c40f297db1b33c1cd3fb8eaf43`；本轮 GPU 计划及前后清单均绑定该值。Dashboard 展示更新只修改离线数据快照，未修改其受保护程序。

H20、驱动 580.126.09 和固定的 linux/amd64 Aerial 镜像 ID `sha256:fe79b31fe1703d6dbca78c72fa4463b0192804c97fb45f97d8ce740513affa24` 已重新检查。镜像多架构索引 ID 与平台镜像 ID 不同，本轮平台镜像没有不匹配。

650 槽授权的持久账本目前预留/计费 646、剩余 4；其中 645 为状态 EXECUTED、1 为 FAILED。失败是 LLR 重放首个计划中的非重入 stream 调用，保留独立失败日志；修复后使用新运行 ID 和冻结计划。槽位是保守计费单位，不是实际 CUDA kernel 或 dispatch 计数。旧授权批次没有重置，也没有合并到新授权中。
