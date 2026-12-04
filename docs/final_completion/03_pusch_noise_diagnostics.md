# PUSCH 噪声诊断

本轮对 index 22、24、42 分别使用与上轮当前运行匹配的 IQ 和 payload 哈希，在 H20 上执行 biased→clean→biased-repeat，以及全新进程的 clean-only 和 biased-only。历史 payload 哈希不存在，故历史 TB 逐位身份不可独立证明；当前帧身份已核对。

| index | 反向顺序 bit errors：biased / clean / biased-repeat | 新进程 clean / biased | 保存 LLR 重放：clean / biased / scaled-clean |
|---|---|---|---|
| 22 | 0 / 3 / 0 | 3 / 0 | 3 / 0 / 0 |
| 24 | 0 / 2 / 0 | 2 / 0 | 2 / 0 / 3 |
| 42 | 0 / 2 / 0 | 2 / 0 | 2 / 0 / 0 |

真实偏置作用于均衡器噪声输入（+36 dB），并非向 IQ 增加 36 dB AWGN。重放实验使用 pyAerial 的去速率匹配、Decoder 和 CRC 接口，单个输入使用新进程。三个样本的 clean/biased LLR 符号翻转均为 0；用 `10^(-36/10)` 缩放 clean LLR 与实际 biased LLR 很接近，但并非逐元素相同。该近似缩放使 22、42 恢复，却使 24 保留 3 个错误，因此不能把全部现象归结为精确的单一比例缩放或确认 Decoder 缺陷。测试数据、数组哈希与运行来源见 `pusch_noise_order_controls.json`、`pusch_noise_process_controls.json`、`pusch_noise_llr_analysis.json` 和 `pusch_noise_llr_replay.json`。

被选中的三个样本不是无偏性能样本。结果支持在此输入范围内进一步关注 LLR 数值敏感性；已测顺序和进程对照没有消除 clean/biased 结果差异，但不能排除所有隐藏状态与硬件差异。总体根因仍为 INCONCLUSIVE；完整 Core Runtime 资格未对这两组诊断单独评定。
