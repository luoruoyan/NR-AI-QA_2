# PUSCH 噪声配对与反向样本

历史统计实验使用 MCS 4、32 PRB、SNR -3.5 dB；偏置为适配器向均衡器噪声输入施加 +36 dB，不是直接改变 IQ。“Clean”是无额外偏置的接收路径，并非无噪声理想输入。历史 64 对中 index 22、24、42 分别为 clean 4、2、2 bit errors，biased 均为 0。原始结果及历史的 IQ 哈希经现有验证器复核。

本轮 `pusch-reversal-controls-20261203-r2` 使用相同配置与 seed 231022、231024、231042，在 H20 重新生成三帧；三帧 IQ 哈希均逐项匹配历史记录。在每个当前帧上按 clean、biased、clean-repeat 顺序执行接收：

| 历史 index | 新 clean 错误位 | 新 biased 错误位 | 新 clean-repeat 错误位 | clean/biased LLR 符号翻转数 |
| --- | ---: | ---: | ---: | ---: |
| 22 | 3 | 0 | 1 | 0 |
| 24 | 2 | 0 | 2 | 0 |
| 42 | 2 | 0 | 2 | 0 |

三个样本均重现了 clean 失败、biased 通过的**现象**。第 22 个样本的新 clean 和 clean-repeat 错误位数不同，且历史 clean 为 4 位；当前两次 clean LLR 的最大绝对差为 0.001953125，现有比较容差内变化比例为 0。该现象值得进一步做顺序反转和新进程对照，但不能仅凭这一次重复确定原因。

历史 payload 哈希未保存，因此不能独立证明重建的 TB 与历史完全一致；当前帧的三次接收使用同一 Frame，当前 payload 位错误、IQ 哈希、LLR 数组及符号翻转数经保存数组复核。CRC 为 SDK 记录值，原始 CRC 数组未单独保存。详情、计划和数组哈希见 `pusch_reversal_reproduction.json`；当前原始 IQ/LLR 数组留在私有服务器。

历史三个样本的 biased/clean LLR 平均绝对值比约为 0.000251，与 `10^(-36/10)≈0.000251189` 接近。均值支持幅度缩放的有限观察，不能单独证明译码差异原因或产品缺陷。

本轮另做了 20 dB、8 对的受控 noise_fault 替代实验，8/8 检测、8/8 clean 恢复；其输入不同于上述三个 -3.5 dB 样本。结果见 `live_gpu_noise_result.json`。
