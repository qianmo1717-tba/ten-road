# 7.6 第三阶段接手入口

先读 [实验总结](03_实验总结.md)、[独立种子预登记](replication/protocol.md)、[首批冻结规则](protocol.md)、[统计与验收草案](validation_draft.md)。本目录优先于历史模板。先核对 main 的当前提交，再查本页之后的新增结果。现阶段未放行 INFO、LAYER。STRESS 为独立 C2 批次，也未执行。正式种子禁用。

## 仓库内可直接复算

Node.js 20+，从本目录进入相应子目录运行。统计与受控测试使用标准 JS，计时列仅在原执行环境可比。先在独立副本生成，再比较文件。

- statistics 目录的 `node analysis.mjs` 从 Git 版本的历史表生成 724 号索引、设计表、历史配对和区间。基于本次快照，不能据此覆盖后续闭环结果。
- `node coverage.mjs` 和 `node power.mjs` 向标准输出写入 T11 和功效表。历史重抽与区间覆盖模拟使用不同预算。
- replication 目录的 `node audit_inputs.mjs` 读取 2.2 清单，复算输入、摘要与既有撤去分支的核对表。`node controls.mjs` 向标准输出写入合成对照 JSON。

## 恢复原始轨迹后

当前未完成首批 17 个文件的全量同步。首批原件为 rev76-stage3-offline.zip，SHA-256 为 6836fd1e60b52438f08a42a010201babd0aaf3b95735cda42d6bfcf0826faab4。保留 Git 原始换行。replicate.py 是本轮准备的辅助脚本，缺少本机环境，尚未做 Python 运行验证。禁止使用临时重写的 replay.py 替换原件。

1. 用 Python 3.12 的 `python -B replication/replicate.py --bundle PATH_TO_ZIP` 核对包和 17 个 Git 对象，仅恢复缺失项，冲突即停。再运行 `python -B check.py` 验证首批账本。补齐后提交、按 Git SHA 回读。
2. 按 [交接文件](../START_STAGE3.md) 复核 archive。通过 recover_raw.py 在独立根下恢复 v22/raw/4000_1761002_HOMO/keep 和 [三种子清单](replication/required_inputs.csv) 的全部九组 keep。清单与文件字节分开检查。只用授权的本机留存副本或已核实分卷。
3. 执行 `python -B replication/replicate.py --raw RAW_ROOT --out NEW_OUTPUT`，检查每个块的输出与时间表。正滞后表示首条有效更新较晚，空值表示同段无更新。该脚本仅执行冻结回放，S3 上游观测审计、独立安全扫描和 B06 仍需另行执行。不得将本页或待运行脚本作为完成证明。

未运行的设计表均为 NOT_RUN，不能直接改名成结果表。不得用历史结果、构造状态或零值填补。
