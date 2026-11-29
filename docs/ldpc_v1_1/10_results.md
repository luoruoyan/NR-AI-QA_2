# LDPC V1.1 host preparation

总体状态为 `HOST_IMPLEMENTATION_PARTIAL`。本次没有启动新的 GPU 用例。历史 V1 的 33 个真实 GPU 用例、Rule 6/6、Parameter 12/12、Pairwise 27/27、three-way 23/25、Fault 10/10 保留在原模型及原证据中。V1.1 当前源码已经变化，旧 GPU 证据不能自动升级为新源码资格。

- `HOST_IMPLEMENTATION_STATUS`：当前源码宿主测试 311 passed、43 historical-evidence deselected；另外此前对本任务依赖的两项历史证据运行 2 passed。新增申请计划绑定测试为纯宿主测试。Recovery 自动续跑和完整回归库仍有缺口。
- `GPU_COVERAGE_STATUS`：`NOT_EXECUTED`，两个三元目标保留为 FEASIBLE_UNVERIFIED。原 RV1 已触达但不合格，原 RV2 在最终 V1 来源下未执行。
- `GPU_REGRESSION_STATUS`：`NOT_EXECUTED`。旧源码的 66 项与 V1 最终源码选定的 39 项为历史数据。
- `RV_INVESTIGATION_STATUS`：`INCONCLUSIVE`。重算 768 个匹配位置均唯一，直接未穿孔系统位位置数为 0，匹配比特与独立参考一致。RV0/RV1 的 payload、encoded 哈希相同，RV1 观察到 138 bit errors，不能由此确认产品缺陷。
- `AI_INTEGRATION_STATUS`：通用 MOCK 的 BG 建议因无有效区分条件被拒绝；标记为离线 fixture 的 Replay 建议通过检查，GPU 未授权执行。Live `NOT_VERIFIED`。
- `REGRESSION_BANK_STATUS`：真实 BG 候选 `EVIDENCE_QUALIFIED` 且 `PENDING_REVIEW`。隔离测试覆盖审核、revision、范围和冻结计划；未进行真实人工批准。
- `RECOVERY_STATUS`：完整预备 bundle 的单案复核和防重复经宿主 synthetic fixture 验证；早期崩溃、实际 GPU orphan 和自动续跑尚未验收。
- `DASHBOARD_STATUS`：V1/V1.1 离线视图、GPU 未执行警示经 AppTest 和 Chromium 验证。
- `GITHUB_PUBLICATION_STATUS`：PRE-ACCEPTANCE 分支发布情况见本次最终回复与服务器发布记录。

新申请计划固定 12 个 LDPC 用例，另列完整旧 GPU 回归 66 个 pytest 节点。两部分分别申请 300 秒上限，完整回归含至少 488 个 LDPC AWGN TB 和 70 个 PUSCH AWGN TB，另有 paired fault 路径。pytest 节点、GPU 用例、传输块和 CUDA kernel 是不同计数。12 个用例的预计覆盖收益不等于实际覆盖。

当前源码 manifest SHA-256 为 `93b8c8b3e18abb8b0e195adea2e66f31ea71875558dedc16b70ccf47e5ba627d`。初步计划和全部输入、目标及预算见 `reports/ldpc_v1_1/ldpc-v11-host-completion-partial-20261129/ldpc_v1_1_gpu_execution_request.json`；状态为 `HOST_IMPLEMENTATION_PARTIAL`，尚不能作为可执行申请。Oracle 源码、SDK commit、coverage model、candidate pool 和 plan 均有独立哈希绑定。计划文件 SHA-256 为 `1c72512245c8c6d19833ddff5f2fc419ffd18b0d93810b8d773c68b76c0caf47`。

执行入口现支持 `--request` 和 `--request-sha256`：运行前重核申请文件、固定计划、模型、候选输入、SDK、来源策略和预算；每轮计划记录申请文件与原始计划的哈希。此检查不代表用户已经授权 GPU，只有另行批准后才能使用。既有 V1 执行入口仍可独立使用，不能将其他入口的运行冒充此申请计划的执行。
