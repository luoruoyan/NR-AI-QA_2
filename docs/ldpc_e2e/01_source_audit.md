# LDPC 端到端源码审计

审计对象：`NR-AI-QA_2`，origin `git@github.com:luoruoyan/NR-AI-QA_2.git`，审计时 HEAD `b74782733cdcfc84b7af60ac26f9bdfb99e07bf4`。历史运行 `ldpc-final-20261129-r5/r6`、`ldpc-final-20261129-verified-r2` 和 `authorized-gpu-20261130-r1` 均存在，历史结果不能作为本轮的新执行。

调用链：`ldpc.cli.create` → `execution_bundle` / `model.build_model` → `feedback.advise` / `ai.llm_client.LlmClient` → `ldpc.cli.execute` / `execution.freeze_plan` → 固定容器 `ldpc.gpu_worker` → `qa.runner.QaRunner` / `adapters.ldpc_adapter.PyAerialLdpcAdapter` → `qa.oracle` / `ldpc.qualification` → `feedback.investigate` → `ldpc.bank` / `regression.review_store` → `dashboard.app` / `dashboard.ldpc`。PUSCH 共用 QaRunner 和现有覆盖、回归模块。

当前缺口：`cli.execute` 的 completed 集合及预算在进程内，checkpoint 在整轮后才写，且单案恢复包在最终 core 资格审查后才产生；`reconcile` 不能自动续跑剩余批次。`ldpc.bank` 只加载 BG-R067 待审候选，`ldpc.regression.change_plan` 未贯通正式执行。未审核候选不能自动批准。

`feedback.advise` 复用现有 LlmClient，具备受限候选校验，但现有 investigation 的确定性反馈不是完整的 Live AI 诊断闭环。进程未检测到 `LLM_API_KEY`、`DASHSCOPE_API_KEY` 或 `OPENAI_API_KEY`；需安全注入项目当前进程，不能用 Replay 伪称 Live。SDK、Oracle、历史报告及既有数据保持不变。新的 200 槽与此前预算分开，必须先有跨进程持久账本并在执行前保守预留。

环境实际布局：本仓库的 `sdk` 和 `environment/stage1-python` 是既有符号链接，最终指向服务器旧目录下的 SDK 和安装依赖。GPU 环境按用户要求只读使用已配置 SDK；宿主测试复用现成第三方 Python 依赖，不改动旧项目代码、Git 状态或报告。公开仓库不包含这些链接指向的资源。
