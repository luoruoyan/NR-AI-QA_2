# AI integration

复用 `LlmClient` 与 `investigation.ai_investigator` 校验器。V1 的 MOCK 风险建议曾调整 RV1 候选顺序并实际进入 GPU。V1.1 宿主实验使用真实 BG 证据 ID 对现有 `BG-DECODER` catalog 建议进行检查。通用 MOCK 给出 LLR 描述，因不能区分 BG raw/wrapper 裁切而拒绝。离线构造的 Replay 建议明确 raw 与 wrapper 比较，可通过校验，但没有执行 GPU，亦没有新增真实 Live 调用。GPU 未获授权，不把建议作为结果或假设验证。

`LDPC-V1-SCOPED-ACCEPTANCE` 将无凭据 Live 列为 `NOT_VERIFIED`，不把 Replay 标为 Live。LLM 不修改 Oracle、预算、合法性、审核或质量门禁。
