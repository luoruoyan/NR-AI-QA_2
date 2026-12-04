# 调查结果与剩余工作

## 真实运行

- 当前源码 `db19381efe6178b7f4a49fac3ddb0803a3d425c40f297db1b33c1cd3fb8eaf43` 的正式 H20 运行 `final-regression-20261203-r1` 收集并执行 66 个 pytest 节点，66 passed、0 failed、0 skipped；前后来源哈希一致。该节点统计包含 Host 断言，不能等同 66 个独立 GPU Case。逐节点原始日志、JUnit 和来源清单位于服务器私有运行目录；逐案例 Evidence Qualification 尚未全部完成。
- 调查替代运行 `noise-live-redesign-20261203-r1` 按单独冻结计划在 H20 执行 8 对 clean/biased/repeat 对照，状态 EXPECTED_DETECTION；8 个 clean 对照和 8 次检测通过案例 Oracle/保存数组复核。Core Runtime 正式资格仍为 NOT_ASSESSED。该 20 dB 受控故障实验不重现低 SNR 反向样本。
- GPU 回归按计划预留 679 槽：旧授权剩余 116 和新增授权 563；噪声诊断另用 24，三对原 IQ 控制另预留 9，BG 扫描及 Decoder 对照另预留 14。新增授权 650 已用 610，剩余 40。账本预留数不是 CUDA kernel 数。
- 便携 Host 测试 394 passed、43 historical-evidence deselected；排除 SDK/GPU 目录。Chromium 访问五页并检查调查与覆盖交互；结果见 `host_and_browser_results.json`。

## AI 与调查

- 前一条缺少判别能力的 PUSCH 建议经过真实 Qwen Live 重设计并通过已有校验；经已登记的 PUSCH noise_fault 替代路径实际执行 GPU。第三次 Live 接收该证据并推荐低 SNR 配对统计；第四次接收三对控制结果，提出状态/顺序方向建议，但补充审查发现缺少能够区分竞争解释的对照。第五次接收本轮 BG 结果并提出组件边界建议，其要求的当前 parity Oracle 尚未执行。64 对新统计实验仍被预算和模块能力阻塞。本轮共计 5 次 Live；格式拒绝和丢失原始响应仍有持久后续动作。
- 现有 `feedback.evaluate` 基于实际 8 对受控数据，将 LLR 缩放假设标为 SUPPORTED、将“全部只是 clean-repeat 变化”的假设标为 REFUTED；只适用于该配置，不能外推为低 SNR 三个反向样本根因。跟进存储尚未与完整正式证据资格、LDPC 入口和最终关闭流程全贯通。
- 历史 BG 九点扫描 4 点 Helper/Native 不一致；历史非调度 Decoder 测试 payload 0 bit error、CRC 0。本轮重新进行九点组件几何扫描与 Decoder/Wrapper 对照，重现 4 点差异和单点 0 bit error/CRC 0；当前扫描未验证完整 parity matrix。调度 PUSCH 影响未建立，保持 KNOWN_COMPONENT_DISCREPANCY。
- 历史低 SNR 64 对中 clean fail/biased pass 3 对、反向 0 对，McNemar p=0.25、配对差值区间 [-0.109375,0]。本轮三对重建 IQ 均与历史哈希匹配，且均重现 clean fail/biased pass；同一当前帧上的 clean 与 clean-repeat 在第 22 对的错误位数从 3 变为 1。历史 payload 哈希未保存、顺序反转及新进程对照未完成，不能认定偏置改善性能、状态污染或 SDK 缺陷。

## 门禁与未完成

使用现有 Gate Engine 对真实节点但未资格化的逐案例证据作预检，CURRENT_RUN `BLOCKED`、DIFFERENTIAL `INCOMPARABLE`、CHANGE_QUALIFICATION `NOT_ASSESSED`。这不是完整正式 Workflow Gate；没有可比的产品变更基线。完整来源再资格仍因独立逐案例证据、Core Runtime 和影响审查未闭环而 BLOCKED；不能以 pytest 通过替代证据资格。

Dashboard 已显示真实诊断及历史实验，但完整的证据钻取和正式 Gate 展示仍需完成；公开数组版权审核未完成，原始数据保持私有。本报告生成时的执行记录与提交状态分开；GitHub 实际状态以远端分支和 PR 为准。不能标记为 GPU 全部合格发布。
