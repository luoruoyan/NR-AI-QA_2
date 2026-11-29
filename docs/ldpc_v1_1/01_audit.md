# LDPC V1.1 审计

目标 checkout 为 `/root/NR-AI-QA_2`，remote 指向 `luoruoyan/NR-AI-QA_2.git`，工作分支为 `feature/ldpc-ai-qa-v1`，起始 commit 为 `226b25f`。工作区包含上一轮尚未提交的 LDPC 代码和证据快照。远端跟踪分支 `origin/main` 为 `322ad23`，其后续差异是 README 编辑，不能覆盖工作区或远端历史。

已核查 `reports/ldpc_v1/ldpc-final-20261129-verified-r2` 的覆盖、实际 GPU 记录、故障记录和运行汇总。合并报告绑定 r5/r6 两个来源，记录 33 个用例。模型 `specs/coverage_models/ldpc.yaml` 是有限配置域。第二个 three-way 缺口没有在最终来源下执行，第一个已执行但结果不充分。

| 项目 | 真实实现和缺口 |
| --- | --- |
| LDPC 合法性和覆盖 | `src/nr_ai_qa/ldpc/model.py` 复用 `schemas/ldpc_case.py` 与 `qa/oracle.py`。三元组依照合法完整配置投影，需求 ID 目前只是归组引用。 |
| GPU 与 Oracle | `adapters/ldpc_adapter.py` / `qa/runner.py` 执行真实链，`qa/oracle.py` 独立计算几何、CRC、匹配索引与载荷。完整 parity 参考没有公开。 |
| 故障 | 八类注入及两个旧故障有一组 paired GPU 证据；没有独立 false-alarm 统计。 |
| RV | A=288/G=768 的 RV1 在 r5 有实际 GPU 输出，CRC 非零和 138 bit errors；RV0 有一致配置的真实对照。RV1 不能由此确认为产品缺陷。 |
| Recovery | `ldpc/gpu_worker.py` 写 batch completion 与 progress，`ldpc/cli.py` 写 checkpoint；未写 LDPC 退出日志并接通安全续跑。既有 `regression/recovery.py` 提供绑定检查与防重复机制。 |
| Regression | `ldpc/regression.py` 是有限合成变更映射，BG 候选处于待审；既有 `regression/review_store.py` / `selector.py` 有审核和选择约束，但没有把新 LDPC 候选接入。 |
| AI | `ldpc/feedback.py` 使用既有 Client；历史 MOCK 改变顺序，Live 无密钥。 |
| Dashboard | `dashboard/ldpc.py` 加载校验后的离线快照；缺少 V1.1 差异、预算和独立误报口径。 |

此前 50 个槽位与后来 80 个槽位均已按保守口径计满。此阶段无新增 GPU 授权。现有风险包括源变更后旧 GPU 资格不可自动升级、组合义务映射不完整、短块非零 RV 的可恢复性未证明、历史数据的 LLR/每 CB 哈希与可信 exit journal 不完整。详细分项见预算账本与后续诊断。
