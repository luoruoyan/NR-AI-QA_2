# LDPC 工作完成情况与新增 GPU 回归（2026-11-30）

**状态：PARTIAL。** 用户在本次工作中批准最多 100 个 GPU 用例。固定容器中先以 `--collect-only` 收集到 66 个 LDPC/PUSCH pytest 节点，再实际运行相同范围。回归结果：**66 passed、0 failed、0 skipped**；pytest 用时 15.54 秒，外层运行 17.29 秒，未触及 300 秒上限。收集不计作测试执行。

为保守控制预算，将 66 个 pytest 节点按 66 个额度记录，剩余 34 个。部分节点是参数校验或其他宿主检查，部分测试内部还运行了多帧 AWGN 或成对清洁／故障路径：这不是 66 个独立 GPU 案例或 66 个独立覆盖目标。该预算口径不能代替 GPU kernel 或统计样本计数。

实际环境为 NVIDIA H20，Compute Capability 9.0，驱动 580.126.09；SDK commit `4f65f97c1d5f701ce911f7dda8f1b1f3f0c7693c`，固定 `linux/amd64` 镜像 ID `sha256:fe79b31fe1703d6dbca78c72fa4463b0192804c97fb45f97d8ce740513affa24`。SDK tracked 工作树检查无修改。运行结果及原始日志在服务器 `reports/ldpc_v1_1/authorized-gpu-20261130-r1/`；日志 SHA-256 `edf5b97729df66c7d09b6d0b48ae68c2f1d74ac7d48e1ec97658c42e76938d50`。

回归之后的源码 manifest SHA-256 为 `f305ccf59e8d60110958655fbf9e1ce1322d7d947b65ccfb8fcb55fc73046d3f`，与更早宿主测试 `host-unified-final-20261130` 的源码哈希相同。**本次回归没有在启动前专门捕获 source manifest**，因此该一致性不证明执行期间源码未变化；该 pytest 批次也未对每条覆盖义务生成新的逐项证据资格审计。

回归通过不等于 LDPC 工程已全部完成：

- 自动从中断的 GPU batch 继续、跨重启累计预算，以及不完整证据的处理仍未完整接入正式执行器。
- 真实 BG-R067 回归候选仍为 `PENDING_REVIEW`；其他 LDPC 回归资产到 Change Impact、正式选择和执行的端到端链路尚未完整接通。
- BG2／单码块／RV1 和 RV2 两个 three-way 缺口未在本次回归中重新进行义务级证据资格核算；历史覆盖仍为 23/25。RV1 的 138 bit errors 仍为 `INCONCLUSIVE`，不能认定 SDK 缺陷。
- 独立 recovery 的并发 checkpoint 和宿主测试通过，不代表已验证真实 GPU 崩溃恢复。历史受控故障检测不能用来宣称误报概率为零。
- LDPC 定向 GPU 申请仍处于 `HOST_IMPLEMENTATION_PARTIAL`。不应通过更换执行入口绕过资格门禁，或以 pytest 总通过数代替该申请所需的逐项证据。

当前源码后续若修改到来源策略覆盖的执行逻辑或配置，应重新评估本批回归是否仍适用；如果必须在新源码上重跑全部 66 节点，现有保守余量 34 将不足，需要额外额度。
