# Coverage closure

V1 的固定 three-way 分母为 25，历史 GPU 实际触达 24、验证 23。未合格的两项均保留在分母中。

| Target | 原始状态 | 当前判定 |
| --- | --- | --- |
| BG2 / RV1 / 单 CB | 已执行，INCONCLUSIVE | FEASIBLE_UNVERIFIED，等待 GPU 授权 |
| BG2 / RV2 / 单 CB | 最终源码批次未执行 | FEASIBLE_UNVERIFIED，等待 GPU 授权 |

`ldpc/closure.py` 使用现有 Schema、独立 TBS/geometry 与独立目标检查器，生成 MCS0、10 PRB、120 RE/PRB、A=288、G=2400 的 RV1/RV2 候选。码率与资源配置和历史 MCS5/G=768 配置不同，必须单独执行与验收。更长 G 不保证译码一定成功。原 V1 模型和 25 项分母未更改，候选池新增两项并以 SHA-256 绑定。预计覆盖收益只是计划值。
