# NR-AI-QA

**面向 5G NR 物理层的软件质量验证项目。** 本项目围绕 NVIDIA Aerial / pyAerial 的 LDPC 与 PUSCH，建立从需求、测试设计、GPU 执行，到结果判定、证据审查和回归分析的可追溯工作流。


## 目录

- [这个项目可以做什么](#这个项目可以做什么)
- [系统如何工作](#系统如何工作)
- [主要能力](#主要能力)
- [查看 Dashboard](#查看-dashboard)
- [运行环境与版本](#运行环境与版本)
- [代码结构](#代码结构)
- [测试与命令](#测试与命令)
- [已有结果与适用范围](#已有结果与适用范围)
- [已知限制](#已知限制)

## 这个项目可以做什么

仅凭“程序运行结束”或“测试显示 PASS”，不能判断接收机是否真的正确：可能没有比较实际比特，可能没有测到关键参数组合，也可能缺少可以证明使用了正确输入和环境的证据。

本项目将这些问题分开处理：

| 工程问题 | 项目中的做法 |
| --- | --- |
| 输出是否正确？ | 使用独立计算、Payload 逐比特比较、CRC、形状及数值契约等 Oracle 检查。 |
| 关键情况是否测到？ | 把需求拆成具体覆盖目标，分别计算规则、参数和组合的目标与实际证据。 |
| 出现异常意味着什么？ | 区分正常信道错误、受控注入、测试框架问题与有待调查的差异。 |
| 代码改变后该重新测什么？ | 根据变更影响、必需目标和预算生成并校验回归计划。 |
| 结果能否复核？ | 将输入、执行环境、Oracle、SDK Probe 和证据绑定到具体运行。 |

## 系统如何工作

```text
需求 / 固定测试域
       ↓
覆盖目标与未满足条件
       ↓
确定性候选生成 ──→ 可选 AI 规划建议
       ↓                    ↓
       └────── 确定性参数、预算和计划校验
                            ↓
               固定环境中的 GPU 执行
                            ↓
                  Oracle + 证据资格检查
                            ↓
           覆盖结果 / 异常调查 / 变更回归
                            ↓
                报告与只读 Dashboard
```

例如，系统发现某个 MCS/PRB 参数对缺少合格证据时，会生成满足约束的完整 PUSCH 候选，独立计算 TBS，再由本地验证器检查。候选若实际进入 GPU，只有对应输入、输出、Oracle 和证据满足要求，才能更新验证覆盖率。**生成案例或 AI 推荐本身不增加已验证覆盖率。**

AI 只参与受控候选的建议和排序；它不能修改测试域、Oracle、预算或最终结论。Mock、Replay 和历史 Live 调用应分别识别。

## 主要能力

### 1. LDPC / PUSCH 测试与 Oracle

项目使用既有 NVIDIA GPU 接口执行 Golden 恢复、Fused/Separable 输出对比、MCS/PRB/DMRS 参数测试、AWGN 测量，以及非法输入契约检查。Oracle 根据案例检查恢复数据、CRC、独立 TBS 计算、输出形状或相应数值契约。

DMRS 错配和噪声方差偏置是**有意注入的受控实验**，用于检查测试系统能否观察到差异，不应直接解释为 NVIDIA 产品缺陷。

### 2. 覆盖目标与组合测试

PUSCH 的需求拆分为可审计的覆盖义务：

- **规则覆盖**：声明的 TBS 等决策条件是否触发并获得所需 Oracle 证据。
- **参数覆盖**：受控 MCS、PRB、DMRS ID、RX 天线等分区是否被验证。
- **Pairwise / 3-way**：声明的参数对或高风险三元组是否有合格证据；目标由合法配置域决定。
- **故障检测覆盖**：实际注入、清洁对照和检测观测是否符合对应策略。

生成的矩阵由独立检查逻辑重新枚举。报告区分计划、实际触达和验证通过；未执行、证据不足、失败、统计不足及阻塞都不自动变成 PASS。

### 3. 基于证据的异常调查

调查工作流将观察、假设和结论分开：针对异常提出可区分的实验，验证输入与预算，再根据 Oracle 和新证据更新假设。无法充分验证时保留 `INCONCLUSIVE`。

例如，BG-R067 是历史上观察到的组件边界差异，完整调度路径影响尚未知；噪声方差受控偏置有 LLR 差异观察，但 BLER 影响仍不确定。这些不是已确认的产品缺陷或修复声明。

### 4. 变更影响与回归

回归工作流将代码或配置变更映射到受影响模块、目标和测试，选择预算内的案例，并冻结执行计划。必要目标缺失、结果状态未知或证据无效时不会自动放行。

系统分别报告**当前运行结果**、**新旧结果是否可比较**和**变更资格**。同版本比较成功，只说明该基线比较在指定条件下成立，不代表产品修改已验证或问题已修复。待审核回归候选不会自动批准。

## 查看 Dashboard

只读 Dashboard 使用公开 Replay，不需要 GPU、Docker 或 API Key。

```bash
python -m pip install -r requirements-dashboard.txt -r environment/requirements-ai.txt
PYTHONPATH=src python -m streamlit run src/nr_ai_qa/dashboard/app.py
```

在运行 Dashboard 的同一台电脑上，用浏览器打开：**http://localhost:8501**。

如果 Dashboard 运行在远程服务器，在自己的电脑终端建立隧道，并保持连接：

```bash
ssh -L 8501:127.0.0.1:8501 <服务器用户名>@<服务器地址>
```

然后在自己电脑的浏览器访问 http://localhost:8501。Dashboard 默认只绑定服务器本机，不应直接暴露到没有访问控制的公网。

页面按项目总览、覆盖与测试规划、AI 辅助、异常调查、回归与质量门禁、测试证据和运行环境组织。缺失证据显示为 `DATA_MISSING` / `DATA_NOT_AVAILABLE`，不会填成 PASS。

## 代码结构

```text
src/nr_ai_qa/
├── adapters/       # 调用被测接口的适配层
├── schemas/        # LDPC / PUSCH 输入模型
├── qa/             # 执行、独立 Oracle 和基础质量逻辑
├── ldpc/           # LDPC 候选、执行计划、故障验证与证据恢复
├── coverage/       # 目标、矩阵、候选、执行和证据资格
├── ai/             # 受控模型客户端、验证和规划辅助
├── investigation/ # 异常、假设、实验与证据反馈
├── regression/    # 变更影响、计划、基线和质量门禁
└── dashboard/     # 只读 Replay 展示
configs/            # 案例、运行和规划配置
specs/              # 需求、追溯关系与覆盖模型
tests/              # Host 测试及 GPU 测试
scripts/            # 固定容器执行入口
data/replay/current/ # 脱敏历史快照、哈希及来源映射
```

历史运行 ID、证据来源和部分兼容标识仍保留版本信息，以免破坏来源追溯；它们不是新的 GPU 运行。

## 运行环境与版本

离线 Dashboard、Host 测试和真实 GPU 测试的环境要求不同。下表的 GPU 版本来自服务器历史 LDPC 运行 `ldpc-final-20261129-r5` 的实际日志和环境记录，不代表本次新执行或当前机器环境已重新验证。

| 项目 | 历史 GPU 验证环境 / 仓库配置 |
| --- | --- |
| GPU | NVIDIA H20，Compute Capability 9.0；日志记录显存 97,871 MiB |
| NVIDIA 驱动 | 历史日志 `580.126.09`；部署时需核对实际驱动及镜像兼容性 |
| SDK | NVIDIA Aerial CUDA-Accelerated RAN，SDK commit `4f65f97c1d5f701ce911f7dda8f1b1f3f0c7693c` |
| 容器 | `nvcr.io/nvidia/aerial/aerial-cuda-accelerated-ran:26-2-cubb`；镜像 ID `sha256:fe79b31fe1703d6dbca78c72fa4463b0192804c97fb45f97d8ce740513affa24` |
| 容器 Python / pyAerial | 历史运行 Python `3.12.3`、pyAerial `2026.2+build.1` |
| CUDA | 历史记录 CUDA `13.3`，实际加载 `libcudart.so.13.3.29`；CuPy runtime 报告 `13020`，与设备驱动 API 是不同字段 |
| Host / Dashboard | Python 3.10+；`requirements-dashboard.txt` 固定 Streamlit `1.51.0`、Altair `5.5.0`、pandas `2.3.3`；`environment/requirements-ai.txt` 固定 NumPy `2.2.6`、Pydantic `2.11.10`、pytest `8.4.2` |

真实 LDPC 和 PUSCH GPU 测试还需要已安装并构建的对应官方 SDK、NVIDIA Container Runtime、固定镜像、项目 `/qa-deps` 依赖及相应 GPU 预算。`scripts/run_qa_container.sh` 在启动前检查镜像 ID 和 SDK commit，以只读方式挂载 SDK；不要通过修改脚本跳过检查来获得历史资格。公开仓库不分发 NVIDIA SDK、原始 IQ 或大型数组。获取 SDK 和镜像需遵守 NVIDIA 的访问与许可条件。

查看实际机器版本时，可在受控服务器上只读运行 `nvidia-smi`、`docker image inspect nvcr.io/nvidia/aerial/aerial-cuda-accelerated-ran:26-2-cubb` 和 `git -C sdk/aerial-cuda-accelerated-ran rev-parse HEAD`；这些查询不会替代完整 GPU 验收。不同机器或不同源码的结果需要重新验证来源与可比性。

## 测试与命令

安装上述 Host 依赖后，在仓库根目录运行便携测试：

```bash
PYTHONPATH=src python -m pytest -q -p no:cacheprovider -m 'not historical_evidence' \
  tests/ai tests/coverage tests/investigation tests/regression \
  tests/dashboard/test_current_workflow.py \
  tests/dashboard/test_public_filters.py \
  tests/dashboard/test_release_portable.py
```

`historical_evidence` 测试依赖公开包未包含的服务器历史报告；被排除不代表通过。查看当前 CLI 的实际参数：

```bash
PYTHONPATH=src python -m nr_ai_qa.coverage.adaptive_cli --help
PYTHONPATH=src python -m nr_ai_qa.regression.cli --help
PYTHONPATH=src python -m nr_ai_qa.investigation.cli --help
PYTHONPATH=src python -m nr_ai_qa.ldpc.cli --help
```

部分覆盖规划和调查命令读取受控服务器历史证据，公开 Replay 不能代替这些输入。真实 GPU 执行需要单独获得官方 NVIDIA SDK 和固定镜像、可用 GPU、对应运行依赖及适当权限；仓库不包含 SDK、原始 IQ 或私有报告。

## 已有结果与适用范围

公开 Replay 记录的声明 PUSCH 域结果如下。分母是当时模型中明确声明的目标，**不是全部 NR PUSCH 功能**。

| 覆盖类型 | 已验证 / 声明目标 |
| --- | ---: |
| 规则 | 13 / 13 |
| 参数分区 | 19 / 19 |
| Pairwise | 60 / 60 |
| 指定 3-way 子域 | 18 / 18 |
| 故障检测 | 4 / 4 |

服务器历史验收使用 NVIDIA H20 和 SDK commit `4f65f97c1d5f701ce911f7dda8f1b1f3f0c7693c`；既有 LDPC/PUSCH GPU pytest 记录为 **66 passed**。两轮各五案例的服务器基线比较记录为 `COMPARABLE_EXACT / COMPARABLE_PASS`。这些数字属于不同测试批次，不能直接相加为独立覆盖量。

公开代码后来进行了整理和命名调整，不能将旧服务器源码的 GPU 资格自动转移到当前源码。公开 Host 测试与 Dashboard Replay 验证也不能代替真实 GPU 验收。

## 已知限制

- 当前覆盖率只适用于声明的测试域，不代表完整 5G NR 一致性认证。
- BG-R067 的完整调度路径影响未知。公开包不含待版权核查的可选 BG 研究探针；缺少时返回 `DIAGNOSTIC_UNAVAILABLE`。
- 受控噪声偏置的 BLER 影响仍不确定；统计不显著不等于证明等效。
- TDL/CDL 不在当前覆盖范围内；没有产品修复前后验证。
- 原始服务器报告、NVIDIA SDK、密钥、IQ 和大型数组不随公开包分发。仓库目前未声明根级项目许可证。

## LDPC AI 驱动验证

项目在现有 LDPC 编解码测试上增加了独立的需求、候选与覆盖模型。测试流程从合法配置生成 RV 和受控故障候选，冻结执行计划，通过 NVIDIA H20 上的 pyAerial 运行，再用独立 CRC、码块几何、速率匹配位和载荷检查评价结果。模型建议只影响候选规划，结果由本地检查和证据决定。

本轮相同源码的两批 H20 运行共执行 33 个案例。20 个 PASS，10 个受控故障达到预先定义的检测条件，2 个 INCONCLUSIVE，1 个为已知 BG 组件差异。声明域内 Pairwise 为 27/27，选定三元组为 23/25。每个受控故障有一个清洁对照，扰码故障并未构成完整扰码序列一致性验证。这些结果不代表完整 5G NR 一致性认证。

运行规划与执行需要按 [LDPC GPU 执行说明](docs/ldpc_v1/05_gpu_execution.md) 配置 SDK 和容器。离线查看时运行 `PYTHONPATH=src streamlit run src/nr_ai_qa/dashboard/app.py`，进入侧边栏的 **LDPC QA**。页面读取脱敏 Replay，不需要 GPU 或 API Key。

![LDPC QA Dashboard](docs/ldpc_v1/dashboard.png)

总体状态为 **PARTIAL**。完整 parity、Live AI、通用恢复、完整回归集成及更宽组合域仍有缺口。BG-R067 的完整调度链路影响尚未确定。详细证据和统计口径见 [LDPC 结果](docs/ldpc_v1/11_results.md) 和 [已知限制](docs/ldpc_v1/12_known_limitations.md)。

## LDPC V1.1 预验收

V1.1 对历史 RV1 结果进行了宿主侧独立索引重算，并生成了覆盖两个剩余三元组的合法候选。结果仍保留在原来的 25 项分母中。新的 Recovery 与回归审核路径已有宿主测试，完整自动续跑仍待完成。

**当前状态为 HOST_IMPLEMENTATION_PARTIAL。** 宿主测试通过，但自动续跑与完整回归资产接入仍未完成；V1.1 新源码尚未执行 GPU 验收。12 个定向用例和单独的 66 项 GPU 回归仅为初步计划，见 [V1.1 结果与说明](docs/ldpc_v1_1/10_results.md)。Dashboard 的 LDPC QA 页面可离线查看 V1 历史结果与 V1.1 状态。

![LDPC V1.1 预验收页面](docs/ldpc_v1_1/dashboard.png)
