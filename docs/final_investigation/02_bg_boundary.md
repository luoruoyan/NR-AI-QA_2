# BG 组件边界

历史运行 `v23-20261127` 在 A=3823、3824、3825 与 R=0.6699、0.67、0.6701 的九个组件点比较 Helper、Native 几何和独立校验。A=3823 或 3824 且 R 为 0.6699 或 0.67 的四点，Helper BG1/K=3872，Native BG2/K=3840；其余五点该选择一致。九点表和实际数据见 `bg_boundary_scan.json`、`boundary_scan.csv`。这些数值来自历史 GPU 结果，不是本轮新扫描。

记录说明两侧阈值常量为 2/3 与 0.67f；已枚举的 86 个 MCS 参数中没有进入该差异窗口。它支持有界组件差异和已枚举表范围内的观察，不证明全部调度路径不可达或产品故障。

本轮完整 pytest 回归中的 `test_native_and_python_bg_disagree_at_release17_threshold` 已实际执行并通过其 BG 差异断言；这是一个新源码上的节点结果，不等于本轮重新执行了上述九点扫描，也不等于该节点已完成逐案例原始 Evidence Qualification。

随后本轮单独运行 `bg-component-controls-20261203-r1`，以独立生成的组件输入在 H20 重新扫描相同九个 A/R 点；9 点几何和二进制输出复核通过，其中 4 点 Helper BG 与由 Native N 及独立几何推断的 BG 不同。计划、输入、输出和数组哈希见 `bg_current_component_results.json`。此新扫描没有完成 parity matrix 验证，不能把它描述为完整编码一致性认证。
