# 当前源码 GPU 回归

正式 `linux/amd64` Aerial 镜像的 ID 与固定入口一致；SDK Commit、H20 及驱动通过预检。`pytest --collect-only` 实际收集 66 个节点。本轮执行 `final-regression-20261203-r1` 中的 66 节点，48 个 LDPC、18 个 PUSCH，66 passed、0 failed、0 skipped。每节点独立预留槽位并保存容器日志及 JUnit；66 份文件哈希、计划和前后源码清单已复核。

源码 SHA 为 `db19381efe6178b7f4a49fac3ddb0803a3d425c40f297db1b33c1cd3fb8eaf43`，计划 SHA 为 `53967bf2ac639e649ecebcdd5f291c1c762701ab2670a8601575a57c7fd91a09`。预留 679 槽：旧授权剩余 116 与新增授权 563。之后 PUSCH 噪声诊断预留 24 槽、三对反向样本控制预留 9 槽、BG 组件扫描及 Decoder 对照预留 14 槽；新增 650 槽已用 610，剩余 40。

这些节点包括 Host 断言和 GPU 断言，不能将节点数等同 GPU Case 数、调用数或 TB 数。逐节点 pytest 运行未全部保存正式逐案例 Oracle/原始数组与 Core Runtime 资格，故 `case_evidence_qualification=NOT_ASSESSED`；66 passed 不等于全量 Evidence/Quality Gate PASS。详见 `full_gpu_regression.json`。
