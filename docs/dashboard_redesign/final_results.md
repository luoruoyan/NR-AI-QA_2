# 实际结果

最终源码 SHA-256：`2dd0b46eda69d24bf8311b02c4b06d9dfa6781894db6ccdfcfc1f1401837bb1b`。最终 PUSCH 定向批次 `scientific-pusch-20261202-r4`；LDPC 定向批次 `scientific-ldpc-20261202-r9` 和 `scientific-ldpc-20261202-r10`。这三批均为 H20、Core Runtime 合格，前后源码清单一致。

PUSCH 4 个不同案例：3 PASS、1 EXPECTED_DETECTION；LDPC 31 个不同案例：20 PASS、10 EXPECTED_DETECTION、1 INCONCLUSIVE。受控故障和不确定结果不能合并为 PASS。当前覆盖数字详见 [覆盖设计](coverage_design.md)。

Host：391 passed，43 historical-evidence deselected；不是 43 项通过。最终完整 PUSCH/LDPC GPU pytest 未重新执行，不能以定向案例或旧 66 节点代替。新增独立授权 200 槽账本占用 171、剩余 29，其中包括失败尝试的保守预留。没有新的 Live AI 调用。Git 修改保留本地审核，不推送。

证据入口：[统一快照](../../data/replay/final_release/snapshot.json) · [案例证据](final_case_evidence.json) · [覆盖矩阵](final_coverage_matrix.json)。历史原始数组和服务器日志不公开；引用标识和 SHA-256 保留供核对。

## 审核状态与剩余工作

- `EVIDENCE_REPAIR_STATUS`: PUSCH 逐案例和当前 Core Runtime 已资格化；当前覆盖仍有大量未执行义务。
- `DASHBOARD_DESIGN_STATUS`: 已重构并可演示；需求明细和回归图谱仍有增强空间。
- `COVERAGE_VISUALIZATION_STATUS`: 需求热图、参数对及三元切片可交互；尚未对所有三元目标和移动端操作逐格验收。
- `AI_EXPLANATION_STATUS`: 历史 Live 决策和拒绝记录可追溯；没有本轮新 Live 结论。
- `INVESTIGATION_REPORT_STATUS`: BG、噪声、RV 契约可查看；受限 BG 解码诊断未完成。
- `REGRESSION_GATE_STATUS`: 三层状态分开；当前源码全量 GPU 回归、自动续跑尚未验收。
- `BROWSER_VALIDATION_STATUS`: 五页、三个视口和所列交互通过；并非所有单元格都做人工点击。
- `GITHUB_PUBLICATION_STATUS`: LOCAL_REVIEW_ONLY，等待用户审核；未执行 push。

外部技能仅从官方固定 commit 读取至缓存，不纳入交付；SDK、受限规范表、私有历史报告和原始数组均不纳入新增暂存路径。根级许可证仍未确定，不声称其他人已获分发授权。
