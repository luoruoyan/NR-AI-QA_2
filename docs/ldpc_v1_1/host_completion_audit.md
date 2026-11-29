# LDPC V1.1 宿主收尾：代码审计

审计时仓库 `origin` 为 `git@github.com:luoruoyan/NR-AI-QA_2.git`，分支 `feature/ldpc-v1-1-closure`，HEAD `9acbdde457c91621b614b217afaf33e3c5f81d55`，工作树无未提交更改。以下是审计时的状态，不能作为本次新运行结果。

调用链：`ldpc.cli.create` → `execution_bundle` → `ldpc.cli.execute` → `freeze_plan` → `gpu_worker` → `qualification.qualify` → `qualify_core` → `prepare_case_bundle`；孤立证据经 `ldpc.recovery.reconcile_ldpc` → `regression.recovery.reconcile`。`ldpc.bank` 借用 `regression.review_store` 和 `regression.selector.approved_candidates`；当前 `execute --approved-regression` 只读取这一候选库。

- Recovery 已能校验部分单案的 journal、输入、计划、Oracle、SDK、probe、日志和数组，并对完成证据执行独立复核。调用 `reconcile` 可防单案重复计数。
- 断点在 `cli.execute`：计数与 completed 状态仅在当前进程内；checkpoint 在一轮后写入、没有稳定的批次预算账本；恢复包直到整个 GPU 运行的来源资格检查结束才生成。早期崩溃缺少足够来源，应保留人工审核，不能猜测重跑。
- `bank.py` 限定 BG-R067 单一类型；现有变更分析 `ldpc.regression.change_plan` 不连接该 bank 到正式选择与执行。其余回归类型、强制目标和注册 Oracle 尚未形成统一链路。真实 BG 候选是 `PENDING_REVIEW`。
- 需新增测试覆盖并发锁/原子 checkpoint、重复 resume、预算累计、source/plan/input/SDK/Oracle/policy 拒绝、已批准与未批准候选和实际计划绑定；只能使用明确标记的宿主夹具，不能将其当作真实 GPU。
- 历史 23/25 three-way、RV1 结果、旧基线和早期未绑定证据保持原状态。当前代码已变动时不得使用旧 evidence 自动声称新源码的 GPU 资格。已有 310 passed、43 deselected 为上次测试记录，不是本轮结果。

实现策略：复用既有单案 evidence qualifier 和候选审核机制；对信息不足的运行停止并要求人工审核，而非根据目录或调用者布尔值推断已执行。README 环境版本从现存 GPU 证据和依赖文件提取，无法确认的字段标注未知。
