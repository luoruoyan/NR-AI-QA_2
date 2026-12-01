# LDPC：新批次准入、GPU 执行和待完成事项

本报告记录 2026-11-30 服务器上的实际执行。测试对象是受控 LDPC 域，不是全部 3GPP LDPC 配置。结果为 **PARTIAL**：新 GPU 覆盖执行已完成，自动中断续跑、完整 GPU pytest 和真实变更验收仍未完成。

## 独立判断执行资格

| 类型 | 当前结论 | 范围 |
| --- | --- | --- |
| FRESH_GPU_EXECUTION_READY | 已满足并执行 | 注册候选经独立参数校验、Oracle 检查和冻结计划约束；使用唯一 Run ID 与持久预算账本。 |
| RESUME_READY | 部分 | 实际已完成证据可复核；未知或无法绑定恢复包的状态需要人工检查。正式 Batch 的受控中断后自动续跑尚未验证。 |
| FORMAL_REGRESSION_READY | 仅限模拟变更和内置案例 | 模拟 LDPC 适配器变更选中两条内置 Golden 并实际执行。没有真实产品变更验收，也没有真实人工批准的新候选。 |
| DIAGNOSTIC_READY | 部分 | BG 边界与 RV 对照已经执行；可选 `BG-DECODER` 诊断模块不可用，未复制受限实现。 |

## 来源与预算

最终源码 Manifest 摘要：`45b2f506ba04a096b7bdfe485a66425e1e477f083e14c94db972e34d02d1a5b6`。SDK commit：`4f65f97c1d5f701ce911f7dda8f1b1f3f0c7693c`，检查时 SDK 已跟踪工作树干净。核心运行来源策略为 `NRQA-CORE-EXECUTION-V1`。源码修复后重新运行的两个 LDPC 批次均为 `CORE_RUNTIME_QUALIFIED`。

用户授权 200 个新 GPU 槽位；本次保守记账消耗 **116**、剩余 **84**。其中初步批次 47，第二轮选择器错误导致的已执行首轮 10，修复后 34 个定向用例 44（故障含清洁和注入两条路径），最终源码模拟变更回归 2，PUSCH 三个 pytest 所涉及的接收路径 13。失败或中断尝试不退款；槽位不是 pytest 数量、传输块数或 CUDA kernel 数量。

完整 66 节点 GPU pytest 本次只重新收集，未完整执行。仅 LDPC AWGN 三个统计节点和重复性节点就声明至少 480 帧，因此不能在剩余 84 槽内按本轮保守策略执行全部回归。历史 66 passed 不等于当前源码的完整回归结果。

## 新 GPU 结果

`e2e-final-coverage-20261130-r2` 和 `e2e-final-faults-20261130-r2` 的 34 个独立 LDPC 候选：22 PASS、10 EXPECTED_DETECTION、1 INCONCLUSIVE、1 KNOWN_COMPONENT_DISCREPANCY；每条均有输入、计划、GPU 结果、Oracle、证据文件及 SHA-256 绑定。受控故障有对应 clean control；目前样本不支持估计误报率，扰码检查的范围有限。

| 声明覆盖类别 | 本次合格目标 / 声明目标 |
| --- | ---: |
| Rule | 6 / 6 |
| Parameter | 12 / 12 |
| Pairwise | 27 / 27 |
| Selected three-way | 25 / 25 |
| Fault detection | 10 / 10 |

这些数字由两个同源码、同覆盖模型、来源合格批次的 `qualified_obligations` 去重合并，并重新检查每个证据文件哈希；不能外推到全部规范空间。原历史 23/25 快照没有被覆盖。

缺口 `BG2 × 单 CB × RV1` 和 `BG2 × 单 CB × RV2` 对应的 `LDPC-CLOSURE-MCS0-RV1`、`LDPC-CLOSURE-MCS0-RV2` 在 `A=288, G=2400`、相应合法输入下均 PASS，payload bit errors 为 0、CRC 为 0。另一组 `GENERATED-GOLD-QPSK-RV1`（`A=288, G=768`）复现 138 bit errors，独立速率匹配检查通过，单次 RV 可恢复性仍为 INCONCLUSIVE；不能将该观察归类为已确认 SDK 缺陷。

BG-R067 再次观察到 helper BG1 与 native BG2 的组件差异，分类 `KNOWN_COMPONENT_DISCREPANCY`。正式原始结果中的 `POTENTIAL_SDK_DEFECT` 是初始观察状态；资格分类保留已知组件差异，不是产品缺陷确认。后续 `BG-R067-ABOVE` 在下一轮执行后，边界假设 `H-BG-THRESHOLD` 在该限定组件域内为 SUPPORTED；完整调度路径影响仍未知。

PUSCH 使用固定容器实际执行了 `P01-GOLDEN`、`P02-CONSISTENCY`、`P04-DMRS` 对应的三个 pytest 节点，3 passed；这些是 PUSCH 冒烟验证，并非完整 PUSCH 回归。该 pytest 批次单独记录日志、JUnit、输入和计划哈希，未单独进行 LDPC 核心运行策略的逐案例资格评定。

## AI 和反馈

此前真实 LIVE 风险建议来自 `qwen3.8-flash` 的 `live-10-risk-20261130.json`，该次记录为 8,870 tokens，保留请求及响应哈希。验证器接受 `GENERATED-GOLD-QPSK-RV1` 和 `BG-R067`；两者均已实际进入新 GPU 批次，前者被加入最初的候选选择。最终源码重验继承了这一已验证选择。

BG 边界新观察进入确定性调查，触发已登记的边界邻域实验和假设更新。这证明实际反馈影响了后续执行顺序；实验属于预先登记、在冻结计划内的候选，不应描述成模型临时创建的任意 GPU 任务。之前 Live 建议的 `BG-DECODER` 因可选研究模块缺失而 blocked；它并未实际运行。

用户追加授权后，又针对当前 GPU 证据实际调用 `qwen3.8-flash` 两次，共 **15,983 tokens**。两次均收到模型响应，但 `reason` 字段超过既定 300 字符上限，严格 Schema 校验拒绝了两次建议；因此这些建议没有进入 GPU 计划，新增 AI 选择效果为 `NO_NEW_CANDIDATE_ACCEPTED`。请求和原始响应哈希、token 和拒绝原因保存在 `live_ai_calls.json`；原始请求／响应仅保留在服务器私有报告。未截断模型回答、放宽 Schema 或使用 Mock 伪称接受。

## 回归、恢复和质量门禁

模拟变更 `src/nr_ai_qa/adapters/ldpc_adapter.py` 经影响分析、独立映射和冻结计划选择 `GOLD-QPSK`、`GOLD-BG1`，最终源码 H20 执行均 PASS。该变更是 `SYNTHETIC_CHANGE_SCENARIO`，不是产品修复。`LDPC-BG-BOUNDARY` 依然 `PENDING_REVIEW`，没有自动批准。

另将本次真实的项目工作区修改 `src/nr_ai_qa/ldpc/cli.py` 与当前 Git HEAD 的文件快照进行 SHA-256 核对，变更来源为 `SNAPSHOT_VERIFIED`。现有影响图尚未映射该路径，因此结果为 `IMPACT_REVIEW_REQUIRED`，不能据此声称真实变更通过回归；这一修改属于 QA 编排代码，不是 NVIDIA 产品变更。

对最终批次第 1 轮，恢复评估从实际来源完整的 8 个案例得到 `RECOVERED_VALIDATED`；重复评估变成 `ALREADY_COUNTED_NO_REEXECUTION`，预算保持 84。BG 组件探针和 RV1 不确定案例没有可自动恢复的完整绑定，保持 `NEEDS_MANUAL_REVIEW`。这是已完成证据的恢复评估，不是进程中断或 GPU 硬件崩溃恢复实验。

按现有 `quality_verdicts` 计算，声明范围内 Current 为 **WARN**，因为存在已知差异和不确定观察；Differential 为 **NO_BASELINE**；Change Qualification 为 **NOT_ASSESSED**。这些结论不是完整产品质量或 3GPP 认证结论。

## 测试、Dashboard 与交付

最终源码 Host 验证：**355 passed，43 historical_evidence deselected**。被排除的历史私有证据测试不是 PASS。更新公开快照后的 Dashboard 与相关测试：10 passed；Streamlit 本机 HTTP 健康检查 200。当前环境未发现 Chromium，可用性以 AppTest 和 HTTP 检查为证，不能声称浏览器已验证。

本地统一 Dashboard 可执行：

```bash
PYTHONPATH=src python -m streamlit run src/nr_ai_qa/dashboard/app.py
```

默认地址 `http://localhost:8501`；远程服务器需 SSH 端口转发。公开快照只包含脱敏摘要与证据引用，不包含 API key、原始 IQ、NPZ 或 SDK 代码。

机器可读汇总及逐义务证据：服务器 `reports/ldpc_e2e/verified-current-20261130-r4/`；逐案例的原始证据位于对应 `reports/ldpc_v1/<run_id>/`。这些服务器报告未自动发布到 GitHub。本次遵循用户要求，没有自动 push；源码、文档和快照均待用户审核。
