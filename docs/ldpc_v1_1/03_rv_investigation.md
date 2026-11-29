# RV-DIAG-V1

历史 RV1 输入为 A=288 bit、MCS5、R=379/1024、BG2、C=1、Zc=40、K=400、K'=304、filler=96、Ncb=2000、RV1、k0=520、E=G=768 bit、Qm=2，项目 profile 关闭 scrambling，decoder 为 10 次迭代，SDK wrapper 将 LLR 转为 float16。计算属于单层、完整环形缓冲区范围。

宿主侧重新读取保存数组，核对 payload、编码输出、匹配输出和接收数据的原始记录哈希，并用独立环形选位与交织参考重新计算 768 个匹配比特，结果一致。所选 768 个位置均唯一，其中直接的未穿孔系统位位置为 0。这是可观测信息分布，不能据此证明译码一定失败。

历史 RV1 结果为 138 个 payload bit errors、TB CRC 17435；RV0 比较的 payload 和 encoded 哈希相同，结果为 0 bit error、CRC 0。历史记录没有 LLR 哈希、每 CB 独立哈希或原始 NPZ 文件级哈希。当前重新计算的文件哈希不能伪装成当时的历史绑定。没有独立契约证明 RV1 必须单次自解码，故保持 `INCONCLUSIVE`。

SDK `LdpcDeRateMatch` 接口暴露 NDI，但当前项目路径固定 NDI=1。已审阅 Python 包装 API，还没有证明跨调用的软合并状态、缓冲区和输出契约，故 `SOFT_COMBINING_NOT_ESTABLISHED`。新申请计划包含原 RV0/1/2/3 和更长 G 的合法候选。计划不预设译码结果。

规范依据：[ETSI TS 138 212 V17.13.0](https://www.etsi.org/deliver/etsi_ts/138200_138299/138212/17.13.00_60/ts_138212v171300p.pdf) 的 5.4.2.1、5.4.2.2，和项目 `qa/oracle.py`。SDK helper 只作交叉检查。
