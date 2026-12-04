# 证据公开边界

`bg_boundary_scan.json`、`boundary_scan.csv`、`bg_decoder_wrapper_results.json`、`pusch_noise_pairs.json` 与 `pusch_noise_statistics.json` 是可追溯的汇总投影，不是原始数组。`final_evidence_manifest.json` 列出服务器私有原始文件的路径和哈希；`scripts/project_investigation_evidence.py` 通过当前工程验证器重新检查后生成。

原始历史 NPZ、私有容器日志和原始 LLM 响应留在服务器。三个反向统计样本没有找到历史原始 IQ/LLR 数组；本轮新建的 3 对数组已保存并与历史 IQ 哈希核对，不能称作原有历史数组。公开数组和版权审查尚未完成。
