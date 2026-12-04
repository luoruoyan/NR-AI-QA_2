# NR-AI-QA

NR-AI-QA 是一个面向 NVIDIA Aerial 5G 物理层软件的测试项目。它通过 pyAerial 调用 GPU 上的 cuPHY，分别检查 **PUSCH 上行接收机**和 **LDPC 编解码链路**，并把测试输入、独立检查、运行环境和证据关联起来。项目适合用来研究一个声明范围内哪些行为已经验证、哪些结果需要进一步调查，以及代码变化可能影响哪些测试。

项目包含真实 NVIDIA H20 实验、受控故障注入和百炼 Qwen 模型调用记录。AI 可以建议风险、案例和调查方向，最终合法性、测试结论与质量门禁由确定性程序和证据决定。仓库中的 Dashboard 是只读离线回放，不需要 GPU 或 API Key。

## 工作流程

```mermaid
flowchart LR
    A[需求与接口契约] --> B[风险与覆盖缺口]
    B --> C[合法候选和组合选择]
    D[AI 风险建议] --> E[确定性验证]
    C --> E
    E --> F[冻结执行计划]
    F --> G[H20 GPU 与 pyAerial]
    G --> H[独立 Oracle 与证据资格]
    H --> I[异常调查]
    H --> J[变更影响与回归]
    I --> J
    J --> K[质量门禁与 Dashboard]
```

每个候选先检查输入和计划；只有实际执行且满足相应 Oracle、来源及证据规则的结果，才用于更新合格覆盖。计划中的案例、模型建议和 Replay 浏览不会被计成新的 GPU 执行。

## 两个测试域

**PUSCH** 测试上行接收机的载荷与 CRC 恢复、TBS、MCS、PRB、DMRS、接收天线配置，以及 Fused / Separable 接收路径的一致性。项目也使用相同 IQ 的清洁与受控偏置对照，观察噪声方差对 LLR 和译码的影响。历史覆盖结果属于声明的 PUSCH 配置域。

**LDPC** 测试 CRC、Base Graph、码块分段、Zc/K/Filler、速率匹配、RV、解码和载荷恢复。独立检查包含 CRC 参考、码块几何、速率匹配索引、输出形状和 bitwise payload；它不声称完整验证所有 parity 矩阵。受控故障使用清洁对照，故障被检出不等于发现 SDK 产品缺陷。

两个测试域共享 AI Client、执行和证据机制、异常调查、回归和 Dashboard，但维护各自的参数约束、Oracle 和覆盖分母。

## 覆盖和实际结果

下表是各自冻结来源下的合格受控域结果。PUSCH 与 LDPC 的需求模型、参数约束和分母独立，不能相加，也不代表完整 3GPP 一致性认证。PUSCH 结果来自 `pusch-full-coverage-20261203-final`，LDPC 结果来自下列冻结来源。

| 覆盖目标 | PUSCH 冻结执行源码受控域 | LDPC 冻结执行源码受控域 |
| --- | ---: | ---: |
| Rule | 13 / 13 | 6 / 6 |
| Parameter | 19 / 19 | 12 / 12 |
| Pairwise | 60 / 60 | 27 / 27 |
| 指定 Three-way | 18 / 18 | 25 / 25 |
| Fault / 输入负向目标 | 4 / 4 | 10 / 10 |

PUSCH 覆盖批次包含 53 条资格结果：51 条真实 H20 GPU Case（49 PASS、2 EXPECTED_DETECTION），另有 2 条 Host 输入校验 PASS（非法 TBS 与 IQ Shape；没有启动 GPU）。所有 53 条结果均有逐案例资格记录；覆盖分母来自冻结的 PUSCH 模型。GPU 统计不把 Host 验证误算作 GPU。LDPC 定向批次有 31 个不同 GPU 案例：20 PASS、10 EXPECTED_DETECTION、1 INCONCLUSIVE；这三类状态不能全部算成通过。

PUSCH 51 个 GPU Case 中包括 Golden、接收机路径一致性、DMRS、MCS/PRB/天线配置、AWGN 和边界组合；两个受控故障对照分别得到 EXPECTED_DETECTION。另两个非法输入在进入 GPU 前由确定性输入校验器拒绝。该覆盖批次绑定源码 SHA `2dd0b46e…1837bb1b`、SDK Commit `4f65f97c1d5f701ce911f7dda8f1b1f3f0c7693c`、计划 SHA `d71ad81d…4623da41`。LDPC 的 31 案例结果保留自己的执行证据来源。

新源码 `db19381e…8eaf43` 上的 `final-regression-20261203-r1` 已在 H20 通过 66 个 pytest 节点，包含 48 个 LDPC 和 18 个 PUSCH 节点；节点数不是独立 GPU Case 数。逐节点 pytest 日志不能替代完整逐案例 Oracle/Evidence 资格，当前完整项目的来源再资格仍未结束。[回归记录](docs/final_investigation/07_gpu_regression.md)说明范围与预算。

逐节点审计区分出 22 个 Host 检查与 44 个 GPU 相关节点；后者的原运行案例级原始资料仍有缺口。新运行另对 P01 Golden、P04 DMRS、P04 SISO 完成三个独立案例的 Oracle、证据和 Core Runtime 资格，不能回填为原节点的原始数据。[资格审核](docs/final_completion/02_regression_evidence_qualification.md)列出范围与缺口。

## AI 辅助与异常调查

已记录的 Live 风险分析接受过 LDPC RV1 与 BG 边界案例，两者后来实际进入 GPU 计划。针对曾被拒绝的 PUSCH 建议，Live AI 重设计了 clean/biased LLR 诊断，随后经冻结计划执行 8 对 H20 受控对照；低 SNR 的三个选定反向样本又执行了顺序反转、新进程和 LLR 重放对照。新观察已反馈 Live AI，其两次回复分别因格式及预算校验被拒，未被当作已执行建议。[调查记录](docs/final_completion/03_pusch_noise_diagnostics.md)保留细节与限制。

- **RV 测试契约复核**：`A=288、G=768` 的 RV1 实验观察到 138 个 payload bit errors，速率匹配检查通过；该配置没有独立的单次恢复成功保证，因而不能认定为解码器故障。此配置选中 768 个校验位位置、没有选中系统位位置；这个结果不适用于所有 RV1 配置。`G=2400` 下的 BG2 单码块 RV1/RV2 取得合格结果，不能替代前一配置的结论。HARQ 软合并尚未验证。
- **BG 组件边界**：本轮 H20 九点组件扫描中有 4 点的 SDK Python helper 与 native 几何不同；一个非调度 Decoder/Wrapper 对照记录 CRC 0、载荷 0 bit errors。当前扫描没有完成完整 parity matrix 验证，完整调度路径的影响未确定；回归候选仍待人工审核，不是已确认 NVIDIA 产品缺陷。[实验记录](docs/final_investigation/02_bg_boundary.md)。
- **PUSCH 噪声偏置**：历史 64 对中有 3 对 clean 失败、biased 通过。重新生成的三个 IQ 哈希与历史记录一致；在顺序反转和独立进程对照下，三个选定样本仍出现这一现象。近似缩放 clean LLR 的解码重放使两个样本恢复，另一个仍有错误；历史 payload 哈希不可核验，不能据此确认总体性能改善或产品缺陷。[实验与限制](docs/final_completion/03_pusch_noise_diagnostics.md)。

## 回归与证据

回归计划把变更映射到需求和候选，校验必需测试并冻结计划，再依据 Oracle 和证据判断结果。系统区分当前运行、基线差分和真实变更资格；模拟变更或同版本重复性结果不能当作产品修复前后对比。未审核候选不会自动批准。

每条可用证据保留运行标识、案例、输入、计划、Oracle、SDK 和来源哈希。原始服务器报告和大数组不在公开仓库中；[统一离线快照](data/replay/final_release/snapshot.json) 保存脱敏摘要和原始证据引用。历史记录只对其执行时的源码有效。

## 运行环境

以下是已记录的 H20 实验环境，部署时必须重新核对实际机器；具体字段见 Dashboard 和 [环境说明](docs/final_release/environment.md)。

| 组件 | 已记录配置 |
| --- | --- |
| GPU | NVIDIA H20，Compute Capability 9.0 |
| NVIDIA driver | 580.126.09 |
| SDK commit | `4f65f97c1d5f701ce911f7dda8f1b1f3f0c7693c` |
| 容器镜像 | `nvcr.io/nvidia/aerial/aerial-cuda-accelerated-ran:26-2-cubb` |
| 镜像 ID | `sha256:fe79b31fe1703d6dbca78c72fa4463b0192804c97fb45f97d8ce740513affa24` |
| 容器 CUDA / pyAerial | CUDA 13.3，pyAerial `2026.2+build.1` |
| Python | GPU 容器 Python 3.12.3；离线工具支持 Python 3.10+ |
| 来源策略 | `NRQA-CORE-EXECUTION-V1` |

CUDA toolkit、实际加载的 runtime、CuPy runtime 与 driver API 是不同字段，Dashboard 分开显示。SDK 和镜像需要按 NVIDIA 的授权和安装流程自行获取；项目不分发 SDK 源码或容器镜像。

## Dashboard 与离线运行

五个页面分别是：项目总览、覆盖与测试规划、AI 辅助、异常调查、回归与质量门禁。侧边栏可选 PUSCH、LDPC 或 BOTH、运行批次和当前/历史证据范围；没有可比证据的内容显示 DATA_NOT_AVAILABLE。AI 流程动画只演示已记录状态，播放操作不会请求模型或启动 GPU。

![统一 Dashboard 项目总览](docs/dashboard_redesign/screenshots/overview_after.png)

真实浏览器截图：[项目总览](docs/final_investigation/screenshots/overview_after.png) · [覆盖与测试规划](docs/final_investigation/screenshots/coverage_after.png) · [AI 跟进](docs/final_investigation/screenshots/ai_followup.png) · [BG 调查](docs/final_investigation/screenshots/bg_boundary_decoder.png) · [PUSCH 噪声调查](docs/final_investigation/screenshots/pusch_noise.png) · [回归与门禁](docs/final_investigation/screenshots/gates.png)。截图展示证据快照和相应来源范围。

```bash
python -m pip install -r requirements-dashboard.txt -r environment/requirements-ai.txt
PYTHONPATH=src python -m streamlit run src/nr_ai_qa/dashboard/app.py
```

在同一台电脑访问 **http://localhost:8501**。若 Dashboard 运行在服务器，可从本机建立 SSH 隧道，然后访问同一网址：

```bash
ssh -L 8501:127.0.0.1:8501 <用户名>@<服务器地址>
```

默认应仅绑定服务器本机；不要将没有访问控制的 Dashboard 直接暴露到公网。

## 测试与复现

便携 Host 测试不需要 GPU 或 API Key：

```bash
PYTHONPATH=src python -m pytest -q -p no:cacheprovider -m 'not historical_evidence' \
  tests/ai tests/coverage tests/investigation tests/regression tests/ldpc_ai_qa tests/dashboard
```

`historical_evidence` 测试需要未公开的服务器报告；排除不等于通过。真实 GPU 测试还需要已构建的官方 SDK、固定镜像、NVIDIA Container Runtime 和明确的执行预算。固定入口是 `scripts/run_qa_container.sh`，其中检查 SDK commit 和镜像；不要为了运行而绕过检查。详细命令和证据边界见 [复现说明](docs/final_release/reproducibility.md)。

仓库的 [Host CI](.github/workflows/host.yml) 只运行便携测试和离线回放，不使用自托管 GPU，也不读取模型密钥。PUSCH 的非法 IQ 检查在纯 Host 缺少 CuPy 时不可执行；该节点已在不暴露 GPU 设备的官方容器中单独通过。

## 项目结构

```text
src/nr_ai_qa/
├── adapters/       SDK 接口适配
├── schemas/        PUSCH / LDPC 用例输入约束
├── qa/             执行入口、独立 Oracle 与基础检查
├── coverage/       覆盖义务、规划及资格检查
├── ldpc/           LDPC 约束、候选、计划和批次辅助
├── ai/             模型客户端和建议验证
├── investigation/  异常、假设和受限诊断
├── regression/     变更影响、选择、基线与门禁
└── dashboard/      统一离线数据读取和五个视图
configs/            用例和运行配置
specs/              需求、追溯及覆盖模型
tests/              Host、GPU、AI、回归和 Dashboard 测试
scripts/            固定容器入口和证据整理工具
data/replay/        经过脱敏和哈希校验的离线快照
```

`adapter` 指 SDK 调用适配层；`oracle` 指期望值或结果检查；`qualification` 指证据资格；`recovery` 指恢复及复核。历史 Run ID 和文件名仍保留在来源记录中，用于追溯，不表示需要安装多套项目。

## 已知边界与许可

当前不覆盖全部 NR 参数空间或 TDL/CDL，不估计故障检测的真实误报率，不证明 RV1 在所有配置下可恢复，也没有验证不存在的 NVIDIA 产品修复。自动 GPU Batch 中断续跑仍需进一步验收。仓库未声明根级项目许可证；第三方资料、SDK 和 3GPP 文档的使用应遵循各自许可，不应假定可以重新分发。
