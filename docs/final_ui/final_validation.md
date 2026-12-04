# 当前工程验收记录

> 本文件记录的是本轮深入调查之前的状态。后续重新核对了平台镜像，并执行了新回归和诊断；最新结果见 [调查报告](../final_investigation/11_final_report.md)。

## 执行与来源

- PUSCH 冻结运行：`pusch-full-coverage-20261203-final`；执行源码 SHA-256 为 `2dd0b46eda69d24bf8311b02c4b06d9dfa6781894db6ccdfcfc1f1401837bb1b`。
- 该运行有 51 个 H20 GPU 案例：49 PASS，2 EXPECTED_DETECTION；另有 2 项 Host 输入校验 PASS。声明域资格覆盖为 Rule 13/13、Parameter 19/19、Pairwise 60/60、Three-way 18/18、Fault/Negative 4/4；后者包括 2 个 GPU 故障对照和 2 个 Host 输入校验。
- LDPC 的 31 个 GPU 案例和 6/6、12/12、27/27、25/25、10/10 覆盖属于冻结运行来源，未因 Dashboard 修改自动取得新源码资格。
- 当前完整项目源码 SHA 见 `final_source_manifest.json` 对应快照 `sources.current_project_source_sha256`。自 GPU 运行起，来源策略覆盖的 `src/nr_ai_qa/dashboard/app.py` 已改变，完整项目状态为 `GPU_REQUALIFICATION_REQUIRED`。
- GPU 新授权账本：84/200 已用，116/200 剩余；不能将本次 Dashboard 变更视作新 GPU 执行。

## AI 与 Dashboard

- 本轮 Live 额度 20，按 4 次使用计账；其中一次因记录脚本错误未能保存返回元数据，按已用保守计数。BG-R067 的 1 条诊断建议通过校验，但 `BG-DECODER` 实验未执行。PUSCH 噪声调查的 2 次有记录建议被拒绝，没有进入 GPU。详见 `live_ai_call_status.json`、`live_ai_diagnostic_20261203.json` 与 `live_ai_pusch_noise_20261203*.json`。
- 便携 Host 测试：380 passed、43 historical-evidence deselected；排除了需要 GPU/SDK 的 `tests/ldpc` 与 `tests/pusch` 目录。被排除不是通过。
- Chromium 在 1440×900、1280×800、390×844 视口打开五页；检查场景切换、需求热力图、参数组合和三元切片点击、动画播放/暂停/单步/复位。结果和截图哈希见 `browser_run.json`，截图在 `screenshots/`。此结果不证明所有用户要求的设计和交互已完成。
- Dashboard 已在本机 `127.0.0.1:8501` 启动；健康检查返回 `ok`。

## 尚未完成

1. 修改后的完整项目需要符合原来源策略的 GPU 再资格；当前机器上的镜像标签 digest 与旧执行记录不同，需要先核实可复现环境及预算。
2. 必须继续核查覆盖页面的需求分类、风险叙事、每个图表的证据钻取，以及调查、回归页面的完整工程解释。浏览器冒烟通过不等于完整设计验收。
3. BG-DECODER 诊断没有执行，PUSCH 噪声的原始历史文件在本机不可用；不能把建议或脱敏快照当作新实验结果。
4. 真实产品变更差分未验证，自动 GPU 中断续跑尚未完整验收。没有运行当前完整源码的 PUSCH/LDPC 全量 GPU 回归。
5. 本轮未提交、未推送，工作树留待审核。
