# 66 节点证据审核

冻结计划、逐节点退出记录、66 份 JUnit 和日志、测试文件哈希及前后源码清单已逐项复核。66 个节点均有通过的 JUnit；按测试函数和固定输入契约分类：22 个 Host 检查、23 个 GPU 组件、8 个 GPU 端到端、7 个 GPU 统计、4 个受控故障和 2 个 GPU 集成节点。节点数不能换算为 GPU 工作次数或唯一案例数。

44 个 GPU 相关节点中，原容器运行的逐案例结果、真实输入数组和 Oracle 原始结果没有保存在该运行目录。按原计划不能从 pytest PASS 补造这些记录，因此原运行的 44 个节点均保留案例资格待定。测试代码和冻结配置可重建 42 个**声明的案例 ID**及其配置哈希；这不证明每帧实际输入哈希或原始数组。逐节点结果及缺口见 `full_regression_node_inventory.json`、`full_regression_case_evidence.json` 和 `full_regression_gaps.json`。

新运行 `completion-pusch-targeted-20261204-r1` 使用独立冻结计划、SDK Probe、正式批处理和案例资格器，补充执行 P01-GOLDEN、P04-DMRS、P04-SISO；3 个案例均 PASS，Core Runtime 为 CORE_RUNTIME_QUALIFIED。案例 JSON 和必要数组在服务器私有证据库，公开哈希与输入绑定见 `targeted_pusch_qualification.json`。新运行与原节点输入契约相同，但**不恢复原运行丢失的原始文件**。

剩余 GPU 相关节点中有 41 项未获得上述三案例的新替代证据；其原计划预留工作量合计 650 槽，仅是历史节点工作量参考，不是可直接执行的补证预算。正式新计划还须说明每类节点如何持久化原始数组、复核 Oracle 与独立 SDK Probe；尚不能把 650 当成准确最终授权申请。
