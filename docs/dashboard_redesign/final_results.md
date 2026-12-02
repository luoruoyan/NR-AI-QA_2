# 实际结果

PUSCH 冻结运行 `pusch-full-coverage-20261203-final` 含 51 个真实 H20 GPU 案例（49 PASS、2 EXPECTED_DETECTION）和 2 个 Host 输入校验 PASS。声明域的 Rule、Parameter、Pairwise、Selected Three-way、Fault/Negative 分别为 13/13、19/19、60/60、18/18、4/4；最后一项包括两条 Host 负向校验。LDPC 在其冻结执行源码下记录了 31 个 GPU 案例及声明域覆盖。当前 Dashboard 源码修改后，完整项目 GPU 再资格尚未完成，不把冻结运行证据升级为当前源码结果。

便携 Host：380 passed，43 historical-evidence deselected；排除了 SDK/GPU 集成目录。Chromium 已渲染五页，检查三种视口和部分图表交互；完整设计验收仍有工作。详见 [当前验收记录](../final_ui/final_validation.md) 和 [浏览器记录](../final_ui/browser_run.json)。

新增 GPU 授权 200 槽，账本记录 84 已用、116 剩余。Live AI 授权 20 次，保守计入 4 次：BG-R067 一条建议通过校验但未执行；PUSCH 噪声建议有两次拒绝记录，另一次结果元数据遗失，计入预算但不声称成功。`BG-R067` 仍为 PENDING_REVIEW；RV1 单次可恢复性和 HARQ 仍未确定。产品变更差分与自动 GPU 中断续跑未完成验收。

当前工作树保留本地更改供审核，本轮没有提交或推送。来源、详细计数和限制见 [验证摘要](../final_ui/final_validation.json) 和 [统一快照](../../data/replay/final_release/snapshot.json)。
