# BG 边界

项目需求登记使用 [ETSI TS 138 212 V17.13.0，6.2.2](https://www.etsi.org/deliver/etsi_ts/138200_138299/138212/17.13.00_60/ts_138212v171300p.pdf)。独立条件为：A≤292，或 A≤3824 且 R≤0.67，或 R≤0.25 时选 BG2；其余选 BG1。九点使用 Decimal 独立计算，见 `bg_boundary_qualification.json`。

Helper 使用 `2/3`，组件代码使用 `0.67f`；它们不是相同阈值，float32 的 0.67 实际约为 0.6700000166893005。A 为 3823 或 3824 且 R 为 0.6699 或 0.67 时出现四处 Helper BG1 与 Native 几何推断 BG2 的差异；其他五点一致。Native BG 是由 N 和独立几何推断，而非直接读取的 BG 返回值。这是组件合成输入，不证明实际调度 PUSCH 不符合规范。
