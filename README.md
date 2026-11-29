# NR-AI-QA

NR-AI-QA 是面向 NVIDIA Aerial 5G NR PHY 的测试与质量分析项目。它将需求覆盖、测试生成、GPU 执行、独立 Oracle、证据审查、异常调查和回归选择连接起来，帮助工程师理解测过什么、结果是否可信，以及仍有哪些风险。

## 工作流程

```text
需求与覆盖目标 → 合法测试生成 → 计划与校验 → GPU 执行
→ Oracle 和证据资格 → 覆盖报告 → 异常调查 / 变更回归
```

- **LDPC / PUSCH 测试**：使用固定 Aerial SDK、独立结果检查与受控故障实验。
- **覆盖与规划**：计算规则、参数、Pairwise、指定 3-way 与故障检测覆盖；分母限定于声明的测试域。
- **AI 辅助**：建议已登记候选的优先级；确定性校验器、Oracle 和证据决定结果。
- **异常调查**：基于证据提出假设和诊断实验；受控注入不等于产品缺陷。
- **回归**：分析变更影响，选择并冻结执行计划，检查证据及可比性。
- **Dashboard**：只读展示脱敏历史 Replay；不会启动 GPU 或发送模型请求。

## 快速启动 Dashboard

Python 3.10+：

```bash
python -m pip install -r requirements-dashboard.txt -r environment/requirements-ai.txt
PYTHONPATH=src python -m streamlit run src/nr_ai_qa/dashboard/app.py
```

公开快照位于 `data/replay/current/`，包含历史来源与摘要；原始服务器报告不随公开包分发。Replay 并非新的 GPU 测试。

## 当前命令

```bash
# 查看覆盖规划与回归工作流的可用命令
PYTHONPATH=src python -m nr_ai_qa.coverage.adaptive_cli --help
PYTHONPATH=src python -m nr_ai_qa.regression.cli --help
PYTHONPATH=src python -m nr_ai_qa.investigation.cli --help
```

覆盖引擎和调查流程使用真实历史证据作为部分输入；公开包不含私有报告，这些依赖不能由 Replay 自动替代。执行 GPU 工作流前需要配置受控运行环境。

远程服务器默认只在服务器本机开放 Dashboard。可在自己的电脑终端运行 `ssh -L 8501:127.0.0.1:8501 <服务器用户名>@<服务器地址>`，保持连接后在自己电脑浏览器访问 <http://localhost:8501>。服务器上需要先运行上述 Streamlit 命令。

## 验证与复现范围

服务器曾在 NVIDIA H20 和固定 SDK commit `4f65f97c1d5f701ce911f7dda8f1b1f3f0c7693c` 上完成真实验收。已有 GPU pytest 为 66 passed；两轮各五个案例的服务器基线为 `COMPARABLE_EXACT / COMPARABLE_PASS`。这只验证同版本基线比较，不是产品修复前后对比。公开源码和服务器验收环境不同，不将公开包宣称为整体 GPU 重新认证。

公开 Host 测试：

```bash
PYTHONPATH=src python -m pytest -q -p no:cacheprovider -m 'not historical_evidence' tests/ai tests/coverage tests/investigation tests/regression tests/dashboard/test_current_workflow.py tests/dashboard/test_public_filters.py tests/dashboard/test_release_portable.py
```

`historical_evidence` 测试需额外的私有历史报告，排除不代表通过。真实 GPU 运行还需要官方 SDK、容器、H20、固定配置和相应证据；不要将 Replay 当成 GPU 执行。

## 限制

- 覆盖率只适用于声明的 PUSCH 测试域，不是完整 5G NR 一致性认证。
- BG-R067 是已知组件差异，完整调度路径影响未知；公开包不含待版权核查的可选 BG 研究探针。
- 受控噪声偏置的 BLER 影响仍不确定；受控故障不等于 NVIDIA 产品 Bug。
- TDL/CDL 不在当前覆盖范围内；不包含产品修复验证。
- 发布包不包含 NVIDIA SDK、密钥、私有报告、原始 IQ 或大型 NPZ。
