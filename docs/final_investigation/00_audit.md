# 审计与来源

2026-12-03，正式检出为 `/root/NR-AI-QA_2`，分支 `feature/scientific-dashboard`，起始提交 `0630beb3fb27326d1bc5f9ff7e267a808b664c06`，远端为 `luoruoyan/NR-AI-QA_2`。本轮修改尚未提交。

PUSCH 冻结批次 `pusch-full-coverage-20261203-final`：51 个真实 GPU 案例，49 PASS、2 EXPECTED_DETECTION，另有 2 个 Host 负向检查；五类模型覆盖为 13/13、19/19、60/60、18/18、4/4。LDPC 冻结结果为 31 个 GPU 案例；20 PASS、10 EXPECTED_DETECTION、1 INCONCLUSIVE。上述均绑定历史执行源码，未升级为当前源码资格。

GPU 账本 `reports/ldpc_e2e/pusch-full-coverage-authorized-200.sqlite`：独立授权 ID `pusch-full-coverage-authorized-200`，200 槽，53 条尝试记录共占 84 槽，剩余 116。Live 授权历史记录为 20 次，其中 4 次已保守计入；本轮另有私有持久账本，并限定本轮最多 8 次。

已通过当前工程 `verify_experiment` 只读复核服务器历史 `v23-20261127` 的 BG-COMPONENT、BG-DECODER、NOISE-NUMERIC、NOISE-STAT 输入、结果、环境、数组与相关 Oracle。原始资料在 `/root/NR-AI-QA/reports/investigation/v23-20261127/rounds/`；没有复制旧工程实现或将原始 NPZ 放入公开项目。文件哈希见 `final_evidence_manifest.json`。

当前本机 H20、Driver 580.126.09，SDK Commit 为 `4f65f97c1d5f701ce911f7dda8f1b1f3f0c7693c`。正式 GPU 入口使用 `--platform linux/amd64`，此平台镜像 ID 实际为 `fe79b31f…ffa24`，与要求一致；不带平台查询返回镜像索引 ID `42d64499…6394`。此前将二者混同的结论已纠正。Source 变化及待完成的动态依赖分析见 `source_requalification.json`。
