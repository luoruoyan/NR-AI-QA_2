# Known limitations

- 旧 23/25 结论和 25 项分母保留。两个候选仅完成 Host 静态合法性，不代表 GPU 通过。
- V1.1 源码在 V1 GPU 验收后变化，当前 GPU 资格须重新执行。
- RV1 的因果机制和单次可恢复性保持 `INCONCLUSIVE`；没有实际 soft combining 实验。
- 完整 parity matrix、全部 NR 参数空间和性能认证不在本次声明范围。
- 单次 clean control 不足以估计 false-alarm rate；scrambling 检查有限。
- Recovery 只对完整已准备 bundle 支持单案复核；早期崩溃和自动执行剩余批次尚需工作和真实 GPU 验收。
- 除 BG 示例外的完整 LDPC 正式回归库尚未完成；真实候选未批准。
- Live 模型没有凭据，`LIVE_NOT_VERIFIED`。当前无新 GPU 授权。
