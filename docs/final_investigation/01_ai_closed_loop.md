# AI 跟进

历史 PUSCH Live 格式拒绝仍保留后续动作；判别能力不足的建议经新的 Live 重设计后通过校验。一次未保存响应的历史尝试保留 OPEN，不能假设成功或失败。历史 BG 建议通过校验，但当前独立研究 GPU 模块不可用，保持 EXPERIMENT_BLOCKED。队列、修订和事件分别见 `ai_investigation_queue.json`、`ai_proposal_revisions.json`、`ai_followup_actions.json`。

本轮两次真实 Qwen Live 分别推荐已登记的 NOISE-STAT 和重设计的 NOISE-NUMERIC。后者补充 clean/biased LLR 与 clean-repeat 波动的判别方式。经冻结计划，现有 PUSCH noise_fault 替代路径实际完成 8 对 H20 诊断；案例级 Oracle/保存数组复核通过，Core Runtime 资格未完成。它不是历史低 SNR 三个反向样本的重现。第三次 Live 将本轮 GPU/Oracle 结果反馈给模型，模型推荐低 SNR 配对统计；该 64 对后续实验受诊断模块和预算限制，未执行。随后按独立冻结计划使用 9 槽执行三个历史 IQ 哈希匹配的配对控制；第四次 Live 收到该结果后提出数值/状态方向建议，已有目录校验接受，但补充审查发现它缺少可区分的反事实和顺序对照，因此保留为需要重设计。第五次 Live 收到本轮 BG 组件结果，推荐需要 `PARITY_ROW_ZERO` 的后续扫描；本轮扫描尚未执行该 parity Oracle，建议仍阻塞。未检出显著差异不能证明无效应。原始响应保存在服务器私有目录；公开建议和哈希分别见 `live_noise_advice.json`、`live_noise_redesign.json`、`live_noise_feedback.json`、`live_reversal_feedback.json`、`live_bg_feedback.json`。

队列采用 SQLite 事务并接入 PUSCH Investigation CLI 的 `ask` 入口；现有 LDPC 专项入口、完整证据反馈及关闭流程尚未全部贯通。当前应用 `feedback.evaluate` 对受控新结果给出范围受限的假设状态，见 `hypothesis_updates.json`；不能通过布尔参数直接将跟进标记为已资格关闭。
