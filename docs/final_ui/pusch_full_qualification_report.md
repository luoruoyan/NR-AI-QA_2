# PUSCH 声明域 GPU 资格报告

## 运行身份

- Run ID：`pusch-full-coverage-20261203-final`
- Frozen plan SHA-256：`d71ad81dcf6f5e5cbcfb6ecf7e91f9301c40a200dbffeba52f4f6bf64623da41`
- Model SHA-256：`0529c54e805ae5c0916b14641672dc1e663bf5da6adf4465f022583b58004b30`
- Source SHA-256：`2dd0b46eda69d24bf8311b02c4b06d9dfa6781894db6ccdfcfc1f1401837bb1b`
- SDK Commit：`4f65f97c1d5f701ce911f7dda8f1b1f3f0c7693c`
- GPU / CC：NVIDIA H20 / 9.0
- Driver：580.126.09
- CUDA：13.3
- pyAerial：2026.2+build.1
- 证据源：`reports/coverage_v2/pusch-full-coverage-20261203-final/`

## 案例与结果

批次中有 53 条独立结果记录，其中 51 条确实执行了 H20 GPU，另 2 条是 GPU 前输入拒绝：`V21-F03-INVALID-TBS` 和 `V21-F04-INVALID-IQ-SHAPE`。后两者没有调用 CUDA，状态 PASS 表示输入契约按预期拒绝非法配置。

| 执行来源 | 数量 | 结果 |
| --- | ---: | --- |
| REAL_GPU | 51 | 49 PASS，2 EXPECTED_DETECTION |
| HOST_VALIDATION | 2 | 2 PASS；未执行 GPU |
| 合格结果记录 | 53 | 全部有资格记录及逐案证据路径 |

两个实际 GPU 检测案例为 `V21-F01-DMRS-MISMATCH` 与 `V21-F02-NOISE-VARIANCE-BIAS`。两者都有清洁对照；它们验证的是受控检测能力，不表示发现 NVIDIA 产品缺陷。低样本 AWGN 项目按既定契约报告，不把有限数据外推成统计等效结论。

## 覆盖资格

资格数据来自 `coverage_summary.json` 和 `evidence_qualification.json`，分母来自该批次冻结的 `specs/coverage_models/pusch.yaml` 模型。未将生成或计划中的候选计作执行。

| 目标类型 | 已资格 / 声明目标 | 未满足 |
| --- | ---: | ---: |
| Rule | 13 / 13 | 0 |
| Parameter | 19 / 19 | 0 |
| Pairwise | 60 / 60 | 0 |
| Selected Three-way | 18 / 18 | 0 |
| Fault / Negative | 4 / 4 | 0 |

模型的范围是声明的 PUSCH 受控域，不是完整 3GPP PUSCH 一致性认证。`TDL-PENDING` 仍属于待规范审查项目，不在上述分母中；原模型明确列出，没有静默把它改成 PASS。

## 资格检查

- 执行前后 Source Manifest 相同；报告记录 `source_unchanged=true`。
- 53 条记录都有 Case ID、Input SHA、Plan SHA、SDK Commit 与证据路径。
- 每条记录的资格文件都为 `QUALIFIED`；各 obligation 的独立 Oracle 检查在 `evidence_qualification.json` 中列出。
- 两个非法输入案例的来源特别标为 `HOST_VALIDATION`，没有混入 51 条 GPU Case。
- `coverage_summary.json` 中五类目标的 `unsatisfied_obligation_ids` 均为空。

## 预算

本轮新批准的独立 GPU 预算账本为 `reports/ldpc_e2e/pusch-full-coverage-authorized-200.sqlite`：200 槽授权、84 槽已计费、116 槽剩余。账本含 53 条执行记录；多帧与配对路径按 reservation slots 额外计费，不能把 53 条结果记录等同 53 个预算槽。

## 环境复现注意

执行结果和容器日志记录了 H20、SDK Commit、CUDA、pyAerial 与镜像标识。2026-12-03 重新使用正式入口指定的 `docker image inspect --platform linux/amd64` 核对，实际平台镜像 ID 为 `sha256:fe79b31fe1703d6dbca78c72fa4463b0192804c97fb45f97d8ce740513affa24`，与入口要求一致。未指定平台时返回 `sha256:42d644994928d7af6b74427bd70864bfe04a8aa6552f2f6ccbbed6b8e5496394`；此前误将其与平台镜像 ID 直接比较并报告不匹配，现予更正。当前 GPU 再资格仍需来源、预算和实际回归，不因镜像匹配自动通过。
