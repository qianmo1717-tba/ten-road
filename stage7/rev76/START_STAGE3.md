# 十车道 7.6 ｜ 第三阶段接手说明

2026 年 12 月 27 日，京哈高速双向十车道先入后出，人机与客货混行。研究题目为《考虑异质性社会价值取向的高速合流区自动驾驶车辆汇入控制模型》。这里的阶段编号属于 7.6。历史 V5 至 7.5 的材料另存于仓库原目录。

**可以开始第三阶段离线验证。INFO 与 LAYER 仍为 0 / 210，尚未放行全量闭环或正式独立验证。** 不重跑已完成的第二阶段。旧索引、冻结快照和计划模板中的“尚未运行”、NOT_RUN、PLANNED 只描述生成时状态。先读本页、[执行方案第 9 节](work/plan76b/实验执行方案.md)、[2.2 报告](v22/tables/report.md)、[第三阶段运行号](v22/tables/stage3_grid.csv)和[总表](work/plan76b/runs.csv)。

同步查阅 [Harness 审阅材料](../../harness/README.md)，尤其是第二阶段 2.1 的查验与选题建议。逐项对照冻结证据记录采用理由。演示和提案不作为实验结果。

## 交给新窗口

> 从 https://github.com/qianmo1717-tba/ten-road 的 main 读取 stage7/rev76/START_STAGE3.md，记录实际起点提交并检查后续是否已有第三阶段结果。按交接文件开始第三阶段，先实际执行只读核验、T05 离线单测、时标与身份测试、同状态 C2/C3/C4 动作传导检查，汇报证据和阻塞。保留前两阶段和负结果。未通过前置检查前不要启动 210 次全量运行，禁止使用正式种子。新代码、运行台账、异常与结论另存到 stage7/rev76/stage3，提交到本仓库并回读核验。

## 如何复核

取仓库完整副本，保持 Git 原始字节。进入本目录，在 Python 3.12 运行以下命令。第一行只查表，第二行校验分卷与文件，第三行仅在需要其余证据时恢复缺失文件，遇到已有不同内容即停止。Windows 建议短路径，检出时禁用换行转换。

```powershell
python -B verify_handoff.py --tables-only
python -B verify_handoff.py
python -B verify_handoff.py --restore
```

[文件索引](archive/manifest.json)覆盖本次公开复核副本。源码、冻结权重、关键主表可单独读取。archive 分卷含补充表、逐车记录、图表、历史试跑和异常材料，同内容文件按索引复原。[公开副本处理记录](publication_edits.json)列出删除个人路径、署名之前的摘要。第一阶段的执行索引和各版 README 记录当时工作环境。请在独立工作副本重建，勿把历史打包脚本直接用于新实验。

**归档边界**　公开复核副本不等同于全部原始轨迹。原始文件清单在恢复后的 work/manifest_*.csv、v21/results/files.csv 和 v22/tables/inventory.csv。SHA-256 只能校验文件，不能重建轨迹。[Releases](https://github.com/qianmo1717-tba/ten-road/releases) 只按已发布、摘要吻合的具体分卷认定可用。未取得原始状态时从冻结程序生成独立的开发回放并标明来源，不能声称复核了缺失的原始逐帧记录。第三方原始数据、问卷和凭据不随公开副本提供。

## 轨迹归档进度

| 已核对的发布 | 内容 | 压缩包 SHA-256 |
|---|---|---|
| [B01 首块八组](https://github.com/qianmo1717-tba/ten-road/releases/tag/rev76-raw-dev-01) | 2.0，3000 辆/h，1761001，000 至 111。8 个原路径，4 份不同的 states.bin | `811b5fd6f53882b77f42a3d6b23ffe39e592a772c3de4d5bffab0ca4eddc7b92` |

[第二阶段去重记录](archive/duplicate_paths.csv.xz)含 13,562 行，按原相对路径、首次去重时保留的副本、字节数、SHA-256 记录。xz 数据的 SHA-256 为 `5f6c0452f4d9b2deeacf5bfc5cace1199d80cb6e4784411c1cce506cae75ac0e`。这是一份历史操作记录，后续已发布的内容可能只在 Releases。以上表格只列已核验的批次，不能据此认定所有轨迹已经上线。

## 按路径查找分卷

截至 2026 年 12 月 28 日，已确认公开的原始轨迹仅为上表 B01 首块。其余 267 卷为传输计划，合计 16,508 份不同内容，压缩前约 155.25 GB。[分卷索引](archive/volume_index.csv.xz) 含首块和计划卷共 34,664 条路径。请在 [Releases](https://github.com/qianmo1717-tba/ten-road/releases) 查找实际附件，草稿、索引和本地打包测试均不算已上传。没有对应附件时须保留本地原件。原日志中的本机路径不公开，[370 项深度检查](archive/deep_checks.csv)保留相对路径、原日志摘要和四个数值，字段顺序见 [deep.cs](work/deep.cs)。

在本目录运行 [recover_volume.py](recover_volume.py)。只传 `--match` 会列出卷名。下载对应 ZIP 后，再加 `--zip-dir` 校验原始内容，用 `--out` 恢复至独立目录。下例会写到 recovered/dev 下。缺卷、摘要不符或已有同名不同内容时，命令返回非零状态。第一阶段以 pilot 为根，第二阶段以 dev 为根。

```powershell
python -B recover_volume.py --match dev/work/raw/ORG-3000-1761001-UNIF-BASE-S000-MIX-C2-C2-TREE/attempt_01/states.bin --zip-dir downloads --out recovered
```

## 按需恢复原始数据

原始状态按 SHA-256 去重。先运行上面的复核副本恢复命令，再把所需的已发布 ZIP 下载到 downloads 目录。[recover_raw.py](recover_raw.py) 依据 8 份实验清单查找同一内容，支持原始工作区或以哈希命名的分卷。只安装标准 Python 即可。

```powershell
python -B recover_raw.py --match work/raw/ORG-3000-1761001- --suffix states.bin --zip-dir downloads
python -B recover_raw.py --match work/raw/ORG-3000-1761001- --suffix states.bin --zip-dir downloads --out recovered
```

第一条仅检查，第二条才写出。也可用 --source 指向已有数据副本。恢复目录应与仓库和源数据分开。缺件返回状态 2，相同文件跳过，已有内容不同立即停止。请按所需运行号筛选，完整展开会占用大量磁盘。仅有清单时无法恢复原始内容。实验运行号、对照关系和统计分母不随去重改变。

## 前两阶段证据

| 版本 | 实际范围 | 证据与限制 |
|---|---|---|
| 第一阶段 | 18 次试跑、两轮出口优化、八组接口联调 | [最终报告](reports/第一阶段_最终验收与第二阶段放行报告.md)、[P3](closing/freeze.json)、[P3.Link1](exit4/link_freeze.json)、[18 次明细](exit4/pilot18.csv) |
| 2.0 | [340 次](work/tables/results.csv)，B01 240、B02 60、B03 40 | [报告](work/02_策略与控制对照.md)。65 次标记，4 次超时。1,736 个出口未决追访后 46 个错过 |
| 2.1 | [280 次](v21/results/v21_results.csv)，B01 240、B03 40，沿用原 B02 | [报告](v21/results/report.md)。52 次标记，1,014 个未决追访后 36 个错过 |
| 2.2 | [180 次](v22/tables/runs.csv)，60 个背景、120 个撤去分支 | [协议](v22/protocol.md)、[120 对](v22/tables/causal_display.csv)、[前缀](v22/tables/prefix.csv)。63 次标记，1,215 个未决追访后 71 个错过。保留[补充尝试超时](v22/tables/timeout_case.csv) |

800 次开发主运行跨版复用种子。2.2 按 study_id 联表，同一保持分支服务两组比较。追访、回放与故障注入另计。原统计窗 [600,2400) 秒，主运行至 3000 秒，个体跟踪 600 秒。不得用追访结局覆盖原窗标记。B01 至 B03 原种子分别为 1761001–1761010、1762001–1762010、1763001–1763010。3000、4000 辆/h 为常规，5400 为压力。

保留 P3 行为和独立 IDM、受约束 MOBIL、五次横移，SUMO 仅作历史对照。P4A、P4B 未替换，不再调出口。111 按 S1 出口分批换道、S2 L3 准入、S3 入口预留排列。动态 L3 未触发切换。2.1 压力档 111−110 耗时增加 2.611 秒，96.3% 在首次规划前累积。B03 共同候选下 TREE 与 MPC 十对汇入耗时相同。

2.2 的 120 对中，54 对改变后车速度，0 对改变请求车耗时，0 对改变 10 秒或 30 秒内对原车对的使用，23 对影响其他入口自动客车。[旧 B03 诊断](v22/tables/bounds.csv)中 24,874 次非空调用只有 164 次存在建议改变的宽松可能性。这不是 C3 实测收益。不能从速度变化推断汇入改善。

## 第三阶段第一批工作

1. 先确定并冻结唯一 TREE 实现。[VORG.cs](v21/VORG.cs) 对应 B01，[VCTRL.cs](v21/VCTRL.cs) 对应 B03 共同候选，[Probe.cs](v22/Probe.cs) 用于 2.2 干预。结合执行方案逐项核对候选生成、响应加权和安全退路。先证明 M3 输出能进入 M4 和 M5，再开始单块闭环。
2. T05 用 0° 至 45° 整数等权、P(Y|θ) = sigmoid(7 sin θ − 3 cos θ)，将角度转为弧度。先验约 0.4863，新增一次有效让行后约 0.6914。该教学例与 2.2 中心化采纳模型分开。控制器看不到真实偏好和群体编号。
3. C0 为对齐时标的匀速，C1 为 22.5°，C2 为固定等权群体，C3 只用同一后车 F 的实际动作和截至决策时新增的至少 1 秒非重叠证据。自动车、受迫制动、重复窗口不更新，换车重置。C4 首步等同 C3，此后按车型、约束状态及开发折标准化速度、间隙、相对速度找已结束的异车历史。排除未来和重叠，匹配失败退回 C2，记录原因与匹配率。
4. 按 R、F、时刻跟踪更新机会、有效更新、预测、改选、限幅、实发、否决、横移、结局。分叉后回到同初态找首个差异。检查车辆守恒、输入配对、200 ms 期限及安全。保留零差和每次失败。先做开发单块，未通过则暂停扩大。
5. 主线 4000 辆/h，111、TREE，764001–764010。HOMO、BIMODAL、UNIF 三群体共 30 个块。INFO 五条件 150 次。LAYER 的 A、D 复用 INFO 的 C2、C3，仅新增 B（M4 固定，M5 更新）和 C（M4 更新，M5 固定）各 30 次。车辆层 B−A，组织层 C−A，交互 D−B−C＋A。按共同种子配对重抽 20,000 次，同步计算四指标 95% 区间。L 耗时上界 < 0，Q 主线直行量下界 ≥ 0，W 主线延误和 E 出口错过率上界 ≤ 0。不得为了正向结论改判据。
