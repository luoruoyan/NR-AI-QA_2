# NR-AI-QA

**AI-Powered Software Quality Assurance for 5G NR PHY**

NR-AI-QA 面向 NVIDIA Aerial / pyAerial，验证 **PUSCH 上行接收机**和 **LDPC 编解码链路**。项目把需求、合法参数、GPU 运行、独立检查、AI 调查、回归和证据连接起来。公开 Dashboard 使用真实记录的脱敏回放，无需 GPU 或 API Key。

## 项目如何工作

```mermaid
flowchart LR
    R[需求与测试义务] --> C[合法候选与覆盖选择]
    A[Live AI 风险与调查建议] --> V[确定性校验]
    C --> V
    V --> P[冻结计划]
    P --> G[H20 GPU / pyAerial]
    G --> O[独立 Oracle 与证据资格]
    O --> I[异常调查]
    O --> Q[回归与质量门禁]
    I --> Q
```

AI 可以提出建议；需求合法性、是否运行、Oracle 和门禁由确定性流程与实际证据决定。被拒绝的建议、已接受但阻塞的建议、替代实验和真实执行分别记录。

## 测试范围和结果

PUSCH 覆盖载荷 / CRC、MCS、PRB、DMRS、接收路径一致性和受控噪声；LDPC 覆盖 CRC、Base Graph、分段、几何、速率匹配、RV、译码和载荷恢复。各自使用独立需求模型和分母。

| 声明目标 | PUSCH 冻结来源 | LDPC 冻结来源 |
| --- | ---: | ---: |
| Rule | 13 / 13 | 6 / 6 |
| Parameter | 19 / 19 | 12 / 12 |
| Pairwise | 60 / 60 | 27 / 27 |
| 指定 Three-way | 18 / 18 | 25 / 25 |
| Fault / 输入负向 | 4 / 4 | 10 / 10 |

PUSCH 覆盖批次包含 51 个真实 H20 GPU 案例（49 PASS、2 EXPECTED_DETECTION）和 2 个 Host 输入负向案例。LDPC 批次包含 31 个不同 GPU 案例（20 PASS、10 EXPECTED_DETECTION、1 INCONCLUSIVE）。这些结果只适用于各自声明域与原执行源码，不代表完整 3GPP 一致性认证，也不自动适用于后续更改的源码。

另有一次 66 节点 pytest 运行全部通过；节点数不是独立 GPU 案例数。其逐案例原始证据存在缺口，不能据此声称完整 GPU 回归资格通过。[回归节点和资格](evidence/investigations/regression/regression_qualification.json) · [证据缺口](evidence/investigations/regression/qualification_gaps.json)

## 从真实实验开始查看

**[调查数据与证据总目录](evidence/investigations/README.md)** 按主题提供实验计划、实际配置、逐点或逐帧结果、AI 建议、校验及原始文件哈希：

- [PUSCH 噪声与 LLR 实验](evidence/investigations/README.md#pusch噪声与-llr-调查)：历史配对、受控故障、三帧复现、顺序反转、独立进程和 LLR 回放。
- [LDPC BG 组件边界实验](evidence/investigations/README.md#ldpcbg-组件边界调查)：九点配置、实际输出、Decoder / Wrapper 对照及限制。
- [Live AI 调查跟进](evidence/investigations/README.md#live-ai建议校验和后续)：原始调用元数据、建议、拒绝原因、后续校验和实际执行之间的关系。
- [回归与质量门禁](evidence/investigations/README.md#回归与质量门禁)：节点清单、证据缺口、正式流程状态及范围限定的门禁结果。

公开 JSON 是真实文件的脱敏投影。经用户授权及安全检查后，项目另提供真实合成测试的原始 IQ / LLR 数组、脱敏 GPU 日志和已记录的脱敏模型上下文与回复；不包含 API Key、NVIDIA 专有源码或 SDK 二进制。[证据清单](evidence/investigations/evidence_manifest.json)记录原始文件哈希及公开投影哈希，保留真实 Run ID、源码和实验身份。发布文件及其哈希见 [发布清单](evidence/publication_manifest.json)。

### 主要调查结论

- **PUSCH 噪声**：历史 64 对中 3 对 clean 失败而 biased 通过，反向为 0，精确 McNemar p=0.25。三个选定样本的顺序反转和独立进程对照仍观察到差异；近似缩放 LLR 回放使两个样本恢复，另一个仍有错误。该结果不证明总体性能改善或产品缺陷，根因仍为 INCONCLUSIVE。
- **LDPC BG 边界**：九个组件输入中四点的 Python helper 与 native 几何不同。一个组件级 Decoder / Wrapper 对照得到 CRC 0、payload 0 bit errors；尚未验证完整 parity 或调度路径影响，不能认定为已确认产品缺陷。
- **RV 测试契约**：一个 RV1 单次传输观察到 payload 错误，但该配置没有独立的单次恢复成功保证，不能据此认定解码器缺陷。HARQ 软合并尚未验证。

## 原始数据复核

[原始数据复核包](evidence/reproducibility/README.md)包含 103 个字节级保真的数组包（含 51 个 PUSCH 与 31 个 LDPC 覆盖案例）、141 份脱敏日志、82 条脱敏案例记录、66 份脱敏 JUnit、10 条脱敏 Live 记录及 4 个原始测试执行脚本。它提供一个无 GPU 的校验命令，可核对文件哈希并用实际数组复算载荷错误、CRC 和 BG 组件结果。部分历史 Live 请求上下文未保存，不能事后补造。

## Dashboard

![Dashboard 项目总览](docs/final_investigation/screenshots/overview_after.png)

五个页面分别展示项目总览、覆盖、AI 辅助、异常调查和回归。异常调查可以选择实际运行及逐点 / 逐帧记录，并下载已核验的原始数组和脱敏日志；AI 跟进把建议校验、阻塞及实际执行分开，并提供已保存的脱敏调用记录。日期来自 Run ID 的记录会明确标注时分未记录。

```bash
python -m pip install -r requirements-dashboard.txt -r environment/requirements-ai.txt
PYTHONPATH=src python -m streamlit run src/nr_ai_qa/dashboard/app.py
```

访问 `http://localhost:8501`。服务器部署可通过 SSH 隧道访问；不应把没有访问控制的 Dashboard 直接开放到公网。

[AI 跟进截图](docs/final_completion/investigation_presentation_screenshots/live_executions.png) · [BG 扫描截图](docs/final_completion/investigation_presentation_screenshots/bg_scan.png) · [噪声实验截图](docs/final_completion/investigation_presentation_screenshots/noise_llr.png)

## 环境与复现

记录中的 GPU 为 NVIDIA H20（Compute Capability 9.0），SDK commit 为 `4f65f97c1d5f701ce911f7dda8f1b1f3f0c7693c`，pyAerial 为 `2026.2+build.1`。驱动、CUDA runtime、toolkit 和容器镜像以实际环境清单为准；SDK 和容器需按 NVIDIA 许可自行获取。

```bash
PYTHONPATH=src python -m pytest -q -p no:cacheprovider -m 'not historical_evidence' \
  tests/ai tests/coverage tests/investigation tests/regression tests/ldpc_ai_qa tests/dashboard
```

离线 Host 测试不需要 GPU 或模型密钥。标记为 `historical_evidence` 的测试需要服务器私有报告；排除它们不表示它们通过。GPU 执行还需要兼容的官方 SDK、容器、来源校验和持久预算。

## 仓库结构

```text
src/nr_ai_qa/      PUSCH、LDPC、AI、执行、Oracle、调查、回归与 Dashboard
configs/           用例与运行配置
specs/             需求与覆盖模型
tests/             Host、GPU、AI、回归及 Dashboard 测试
scripts/           执行入口和证据整理工具
data/replay/       离线 Dashboard 快照
evidence/          按调查主题整理的实验、原始数据与来源清单
docs/              技术说明和历史来源记录
```

为保持既有导入、复现与原始证据完整，内部模块和历史 Run ID 保留原名；公开入口按功能组织。项目没有声明根级许可证，第三方 SDK 与 3GPP 材料受其各自许可约束。
