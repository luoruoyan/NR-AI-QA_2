# 可复核实验数据

本目录公开当前调查中经过核对的合成测试数据：**103 个原始数组包、141 份脱敏日志、82 条脱敏案例记录、66 份脱敏 JUnit、10 条脱敏 Live 调用记录和 4 个项目测试执行脚本**。服务器原件未删除。[清单](manifest.json)列出每个文件的原始路径、Run ID、原始和公开 SHA-256、数据形状与类型。

数组包是逐字节保留的原始 NPZ。调查数组包的文件 SHA-256 与原运行证据一致；覆盖批次的完整 NPZ 文件哈希是本次发布时计算的，另用原案例证据中先前记录的 IQ / 数组字段哈希逐案核对。它们包含项目随机种子生成的合成测试输入和实际组件/GPU 输出，不包含 SDK 源码或二进制。NVIDIA SDK、容器及其他第三方材料仍受各自许可约束；本目录不声称获得额外的 SDK 分发权。

## 覆盖案例原始数据

- [PUSCH 案例索引](case_records/pusch/case_index.json)：51 个真实 GPU 案例，每个索引项关联实际参数、数组和脱敏结果记录。每个已保存 IQ 均与原案例证据哈希一致；涉及多帧的案例，原 NPZ 只包含已保存的首帧，不能代表其余帧的原始数组。
- [LDPC 案例索引](case_records/ldpc/case_index.json)：31 个真实 GPU 案例，每个数组均与案例证据中的 payload、encoded、matched 和 received 字段哈希对应。
- [PUSCH 逐案例日志](logs/coverage/pusch/)与 [LDPC 两批运行日志](logs/coverage/ldpc/)经过脱敏；LDPC 是批次日志，不冒充逐案例日志。它们的完整日志文件哈希在本次发布时计算。

每个案例仍绑定各自原始 Run ID、源码、计划、Oracle 和资格范围，不因公开而自动获得当前展示源码的资格。覆盖页面可从需求的“详细执行结果与证据”选择案例并下载原数组、结果记录和可用日志。

## 查看调查实验

- [BG 九点扫描和单点 Decoder 数组](arrays/ldpc_bg_boundary/scan_and_decoder.npz)，对应[配置和结果](../investigations/ldpc_bg_boundary/)。
- [PUSCH 三帧复现数组](arrays/pusch_noise/reproduction_three_frames.npz)，对应[计划](../investigations/pusch_noise/reproduction_plan.json)和[结果](../investigations/pusch_noise/reproduction_results.json)。
- [顺序与进程对照数组](arrays/pusch_noise/order_controls/)，对应[实验计划](../investigations/pusch_noise/order_and_process_plan.json)及[顺序](../investigations/pusch_noise/order_control_results.json)、[进程](../investigations/pusch_noise/process_control_results.json)结果。
- [九个 LLR Decoder 回放数组](arrays/pusch_noise/llr_replay/)，对应[计划](../investigations/pusch_noise/llr_replay_plan.json)和[结果](../investigations/pusch_noise/llr_replay_results.json)。
- [受控故障数组](arrays/pusch_noise/controlled_fault_frame.npz)与[八帧摘要](../investigations/pusch_noise/controlled_fault_results.json)：现有原始数组对应第 0 帧，不应视为包含全部八帧的数组。
- [脱敏日志](logs/)包括组件扫描、噪声实验、LLR 回放的一次失败尝试及后续成功运行，以及 66 个回归节点日志。日志只能证明其记录的执行内容，不能替代缺失的逐案例 Oracle/资格证据。
- [回归节点 JUnit](junit/regression/)与 [节点清单](../investigations/regression/node_inventory.json)：66 份原运行 XML 均与原证据哈希绑定，公开版本经脱敏；它们只证明节点级测试结果。
- [脱敏 Live 调用记录](ai/)保留已保存的模型回复和调用信息。其中 3 条保存了结构化请求上下文，另外 7 条当时未保存上下文，明确标为 `NOT_RECORDED`。这些文件不是完整原始 HTTP 请求或响应字节，也不包含鉴权信息。
- [原始测试执行脚本](runners/)与原计划中记录的脚本哈希一致；重新运行 GPU 实验仍需要兼容的 NVIDIA SDK、环境与授权预算。

日志与模型记录经过密钥、服务器路径等脱敏，故其公开文件哈希可以不同于原文件哈希；两者均在清单中记录。历史记录及脱敏结果不自动获得当前项目源码的 GPU 资格。

## 无 GPU 复核

在仓库根目录安装 `environment/requirements-ai.txt`，然后执行：

```bash
PYTHONPATH=.:src python scripts/verify_reproducibility_evidence.py
```

校验程序不请求模型、不启动 GPU。它检查文件哈希、数组形状和数据类型，检查 66 份 JUnit 的节点结果、51 个 PUSCH 与 31 个 LDPC 覆盖案例的已记录字段哈希，并从实际数组复算 9 个 LLR 回放的 payload bit errors / CRC、15 条顺序与进程观测、9 个 BG 扫描点形状和组件 Decoder 对照，以及 9 条三帧复现的 payload 错误。它不宣称验证完整 parity、HARQ 或产品修复。

被选中的三个低 SNR 样本是针对异常的诊断样本；历史 payload 身份不能独立核验。LLR 近似缩放结果不能推广为总体性能结论。BG 差异的调度路径影响仍未建立。
