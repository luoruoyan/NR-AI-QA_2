# BG Decoder 和 Wrapper

历史非调度组件实验 A=3824、R=0.67：Native K=3840，Helper 裁切 K=3872；raw shape [8448,1]，wrapper shape [3872,1]。历史数组经现有验证器复核：raw 与 wrapper 前缀一致、wrapper 与源前缀一致，payload 0 bit error、CRC 0。原始数组私有位置及 SHA-256 见 `final_evidence_manifest.json`，汇总见 `bg_decoder_wrapper_results.json`。

本轮独立冻结的 `bg-component-controls-20261203-r1` 使用公开 SDK 原生和 Wrapper API 在非调度组件输入上再次执行：raw/wrapper 前缀一致、payload 0 bit error、CRC 0，独立 CRC/分段参考及数组复核通过，见 `bg_current_component_results.json`。它是注册实验的组件级替代路径，不声称原有研究模块本身已恢复；该替代实验没有验证完整 parity matrix 或调度链路。

单个非调度输入不能证明调度 PUSCH 的影响，也不能排除其他输入的影响。当前项目仍缺少 `investigation/gpu_experiments.py` 这一可选诊断执行模块；需要该原模块和完整 parity Oracle 的后续请求仍为 EXPERIMENT_BLOCKED。
