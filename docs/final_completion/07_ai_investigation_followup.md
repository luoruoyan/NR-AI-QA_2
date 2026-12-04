# AI 调查跟进

持久跟进队列保留每个拒绝、原因和下一动作，见 `ai_followup_ledger.json`。先前缺少判别能力的建议没有被批准为已执行；其后进行的顺序、进程和 LLR 重放属于独立确定性诊断。

本轮将新的脱敏观察反馈给真实 Qwen：首次回复因 explanation 超长被 schema 拒绝；未截断原回复，发送了格式修复请求。第二次响应因当前反馈任务没有新 GPU 执行预算而被现有校验器拒绝；没有执行该建议。两次原始响应保留私有，公开哈希和校验状态在 `live_pusch_feedback.json` 与 `live_pusch_feedback_repair.json`。原有一次历史格式拒绝仍待处理；历史未保存响应不能恢复或假设成功。

跟进队列已接入 PUSCH Investigation，尚未将 LDPC 工作流、正式证据资格和候选关闭机制全部贯通；不得将待办视为假设已确认。
