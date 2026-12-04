# BG Decoder、Wrapper 和 Parity

本轮单点非调度组件对照中，原生输出与 Wrapper 前缀一致，独立 CRC/分段参考匹配，payload 0 bit error、CRC 0；完整输入、数组及源绑定见 `docs/final_investigation/bg_current_component_results.json`。这是 SINGLE_POINT_CHECK，不代表九个点均执行 Decoder。

本轮扫描完成几何与二进制输出检查，没有完成完整独立 parity matrix 检查；相关建议需要合法授权且真正独立的 parity Oracle。当前结论为 FULL_PARITY_ORACLE_NOT_VERIFIED，调度路径影响 NOT_ESTABLISHED，BG-R067 保持 KNOWN_COMPONENT_DISCREPANCY 和 PENDING_REVIEW。
