# PUSCH 配对统计

历史 64 对：PASS/PASS 50、PASS/FAIL 0、FAIL/PASS 3、FAIL/FAIL 11。Clean BLER 14/64=0.21875，biased BLER 11/64=0.171875；差值 biased-clean 为 -0.046875，配对 bootstrap 95% 区间 [-0.109375, 0.0]，双侧 exact McNemar p=0.25。配置、种子和记录见 `pusch_noise_statistics.json`。

结果不足以证明偏置改善或恶化总体性能，也不足以证明两者等效。三个反向翻转可能有多种解释；本轮三对 IQ 哈希匹配并完成 clean/biased/clean-repeat，但它们是被选中的反向样本，不能作为新的总体统计样本；仍缺少完整的顺序反转与新进程对照，不能确定机制或认定产品缺陷。结论为 STATISTICAL_INCONCLUSIVE。
