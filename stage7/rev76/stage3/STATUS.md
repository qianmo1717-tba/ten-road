# 7.6 第三阶段接手入口

更新于 2026-12-28。以 GitHub main 的当前提交为准。先核对[实验总结](03_实验总结.md)、[当前 724 个运行号](current_runs.csv)、[追加实验预登记](replication/protocol.md)、[首批冻结规则](protocol.md)和[统计与验收草案](validation_draft.md)。首批 README、历史索引和设计表保留生成时状态。

| 批次 | 已完成 | 说明 |
|---|---:|---|
| 既有开发 | 358/358 | 未重跑第一、二阶段 |
| INFO / LAYER | 0/150 和 0/60 | 同车证据未改变最终影子指令，尚未放行 |
| STRESS | 2/156 | 固定 C2 的 765001 BASE 配对完成 |
| 离线回放 | 首批 3 组、追加 9 组 | 不占闭环运行号。追加提交 7a9b62d |

第三阶段闭环完成 2/366。不得把未运行项当作零效应，不使用正式种子。后续从本仓库读取代码、权重、计划和已公开记录，核对新提交，使用独立工作目录保存原始轨迹。原始状态大文件依赖本机留存或已核验的发布分卷。摘要不能用于重建这些文件。未启用云端工作流。

## 只用 GitHub 核验

保持 Git 原始字节，关闭自动换行转换。从 rev76 按[交接说明](../START_STAGE3.md)先运行 `python -B verify_handoff.py --restore`。进入 stage3，在工作副本中使用 Python 3.12，启用断言。

```powershell
python -B check.py
python -B replication/replicate_terminal.py
python -B replication/audit_run02.py
python -B stress/check_base.py
```

- 第一个脚本核验首批账本，第二个核验 [17 份原件](replication/first_files.json)。缺失的 9 份已补至 cc33dcf。可选原始包 rev76-stage3-offline.zip 的 SHA-256 为 6836fd1e60b52438f08a42a010201babd0aaf3b95735cda42d6bfcf0826faab4。
- 第三个重新生成 blocks.csv 和 exceptions.csv，检查身份、时标、C4 供体、竞价、终点缺测与动作差异。第四个按顺序读取 [12 份 ZIP 分卷](stress/)，核对[文件清单](stress/base_inventory.csv)、安全记录和四项统计量。分卷含预约、配置、逐车、逐秒、推理、候选、控制及扫描表。两份 states.bin 和含本机路径的日志仅保留摘要，编译产物可重建。配置中的 PLANNED 是冻结的计划字段。
- 历史统计使用 Node.js 20+。在 statistics 运行 `node analysis.mjs` 重建当时的历史索引等表，`node coverage.mjs`、`node power.mjs` 输出 T11 和功效算例。replication 的 `node audit_inputs.mjs` 与 `node controls.mjs` 复算输入核对及构造对照。历史分析不覆盖 current_runs.csv。

## 本机复现

在独立输出目录运行。RAW_ROOT 下按原目录放 v22/raw/4000_种子_群体/keep，含 1761001 三组、1761002 HOMO 缩放组和[追加九组](replication/required_inputs.csv)。重放脚本先逐文件校验。不要用其他轨迹填补缺失文件。

```powershell
python -B replication/replicate_terminal.py --raw RAW_ROOT --out NEW_OUTPUT
python -B replication/availability.py RAW_ROOT
python -B replication/audit_run02.py RAW_ROOT SCAN_ROOT
python -B stress/base.py NEW_BASE_OUTPUT
```

- 冻结原版 replicate.py 在末帧缺测时中止。另存的修订版仅对末帧放宽观测存在性，保留竞价且不推断执行。逐次耗时与压缩包摘要可能因机器变化。比较时按种子、群体、时刻和车辆对齐。
- availability.py 生成 prefirst.csv、prewindows.csv 和 R00189.csv。仓库中窗口表使用 gzip。SCAN_ROOT 含以 4000_种子_群体 命名的九个独立扫描目录。将对应 keep 的 states.bin、cars.csv 和扫描所需文件复制到独立目录，使用冻结 v21/scan.cs 编译的 scan.exe 逐个扫描。audit_run02.py 始终核对随仓库发布的 run02，并在提供两个参数时比对新扫描和留存表。
- BASE 重跑依赖 Windows、.NET Framework 64 位编译器、Python 3.12、NumPy、CPU PyTorch 和归档恢复后的 v22 权重。输出目录须不存在。只运行首对，不能用同一脚本冒充其他压力工况。下一步先核实压力参数和实际仿真行为，再扩展。INFO 与 LAYER 先完成两层动作传导、时标、安全和退路检查。
