# PUSCH 配对统计

历史 64 对分别为 PASS/PASS 50、PASS/FAIL 0、FAIL/PASS 3、FAIL/FAIL 11。Biased 减 Clean 的 BLER 差为 -0.046875，配对 bootstrap 95% 区间 [-0.109375, 0]，双侧 exact McNemar p=0.25。样本不足以证明偏置改善、恶化或等效。

本轮针对三个反向样本的 9 个顺序/独立进程任务与 9 个 LLR 重放是选择性诊断，不加入 64 对性能统计；20 dB 的 8 对受控故障也属于另一配置，不混算。历史参考及完整统计见 `docs/final_investigation/pusch_noise_statistics.json`。
