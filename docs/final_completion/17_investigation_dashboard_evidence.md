# 调查展示和证据核对

页面的 Live 调查跟进按「建议与校验」「阻塞与下一步」「实际执行与反馈」分组。已校验建议、诊断入口被阻塞、另一受控实验实际执行，以及仅对现有结果进行的 Live 反馈彼此独立；后者不代表新 GPU 执行。拒绝记录保留格式、预算或判别能力原因以及后续结果。

BG 组件扫描使用 `bg-component-controls-20261203-r1` 的九条真实配置与结果，原始数据保存在服务器的 `reports/final_investigation/bg-component-controls-20261203-r1/`。`private_arrays.npz`、`worker_result.json` 和 `execution.json` 的 SHA-256 与公开结果匹配；计划哈希按原策略对去掉 `plan_sha256` 字段后的规范化 JSON 验证，而不是直接对完整文件字节哈希。Native BG 由 N/独立几何推断，检查范围不包括完整 parity 或调度路径；Core Runtime 未评估。

噪声时间线分别引用历史 64 对结果、20 dB 受控故障、三帧复现、顺序/进程对照和 LLR 回放。日期来自 Run ID，记录未提供时分，不能据此推断同日实验的精确先后。`pusch-order-process-20261204-r1` 的 9 个数组和 `pusch-llr-replay-20261204-r2` 的 9 个数组全部与各自记录的 SHA-256 匹配。原始 IQ/LLR 为服务器私有资料；Dashboard 提供脱敏结果下载、逐任务哈希和原始运行目录，不将子集称为完整原始数据。三个选择性样本不能作为总体性能估计。

当前代码调整了 Dashboard 展示层，完整源码哈希发生变化；原 GPU 记录仍绑定原执行源码，不自动取得新源码资格。无需为了该展示变更虚构新的 GPU 结果。

浏览器测试：`tests/dashboard/browser_investigation_presentation.py` 在 8501 检查五页渲染、三个 Live 选项卡、BG 扫描、顺序/进程与 LLR 回放选择、1280 和 390 像素视口；截图位于 `docs/final_completion/investigation_presentation_screenshots/`。Dashboard 测试：`pytest -q tests/dashboard -p no:cacheprovider`，52 passed。
