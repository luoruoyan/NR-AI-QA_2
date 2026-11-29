# AI risk planning

`nr_ai_qa.ldpc.feedback.advise` prepares the declared model hash, registered legal candidates, requirement IDs, predicted targets, oracle checks and cost. It reuses the existing `LlmClient` for replay and live modes. A strict schema and local ID/requirement/hash checks accept or reject suggestions. No suggestion can modify a case, Oracle or verdict.

The r5 MOCK recommendation selected `GENERATED-GOLD-QPSK-RV1` for risk investigation. The deterministic planner placed it fourth, after the mandatory BG and Golden cases. It actually executed and produced an inconclusive standalone-RV observation. This is a mock-fixture planning effect, not a new model inference. The run records zero Live calls. The process did not contain a configured API key or model. A separate offline-fixture replay and Live-unavailable check were performed against an earlier model; they do not establish Live functionality for this new run. Live remains `LIVE_NOT_VERIFIED`.
