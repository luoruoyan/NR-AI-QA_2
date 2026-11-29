# Independent Oracle review

| 检查 | 来源及范围 | 分类 |
| --- | --- | --- |
| TB/CB CRC、分段比特 | `qa/oracle.py` 的多项式计算与 `segmented_reference` | INDEPENDENT_REFERENCE |
| BG、C、Zc、K、filler | `geometry` 的项目声明范围 | INDEPENDENT_REFERENCE |
| RV k0、选位、交织 | `matched_indices` / `matched_reference`；以 SDK 实际编码位作为输入 | INDEPENDENT_REFERENCE，对完整 parity 有限制 |
| Native shape、SDK helper | GPU 实际形状与独立几何对照，helper 单独记录 | SDK_CROSS_CHECK |
| Payload | 原始与恢复 bitwise 对照 | INDEPENDENT_REFERENCE |
| Clean/Injected | 同源 payload、注入位置、实际差异和 CRC，重新读取 NPZ | METAMORPHIC_CHECK |
| Parity | 公开包没有完整独立矩阵 | NOT_VERIFIED |

新增负向宿主测试覆盖篡改索引、RV、输入哈希、码块顺序、Oracle/plan 绑定、伪造 EXPECTED_DETECTION 和缺失 clean control。它们不启动 GPU。Rate Matching PASS 只能证明所观察编码位的选位与交织符合该参考，不能证明 decoder 必然成功。
