# Recovery

`ldpc/recovery.py` 复用 `regression.recovery.reconcile`，对 case/input/plan、SDK、Oracle/source、probe、process exit、container log、运行时库和原始数组进行绑定。新 worker 保存通过案例的数组；新执行器在核心来源复核后为合格案例准备不可变 recovery bundle。`python -m nr_ai_qa.ldpc.cli reconcile --run-id <run> --recovery-case <case>` 能对完整 bundle 单案复核，并通过既有 checkpoint 防重复计数。

隔离宿主 fixture 测试完整 bundle、重复恢复、输入/SDK/Oracle/plan/source/model 不一致、证据篡改和缺失退出日志。GPU runtime 资格在 synthetic fixture 中替身处理，不能作为真实 GPU 恢复结果。现有历史 LDPC 运行缺少上述 per-case exit journal，不能补造；早期崩溃、core 资格生成之前的窗口仍为 `NEEDS_MANUAL_REVIEW`。该命令目前不自动继续执行剩余 batch，完整的多轮自动 Resume 尚未验收。
