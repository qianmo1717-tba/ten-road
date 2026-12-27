# 第一阶段复核与交接索引

先读 closing/gate.csv、closing/freeze.json、exit4/link_freeze.json。P3 是行为基线。P3.Link1 仅拆分 S1、S2、S3 开关，保留原物理模型与已核对的 000、111 行为。P4A 与 P4B 均未采用。第二阶段 340 次尚未运行。

| 复核问题 | 文件与判据 |
|---|---|
| 18 次原记录 | closing/summary/P3 下的 results、data、safety、replay、PILOT_gate、coverage、queues、paired 等 CSV。用 no 加 id 连接 cars_all、actions、exit_audit。原 q 和 Q 大小写敏感，另给 exit4/pilot18.csv 兼容表 |
| 原模型与回归 | closing 含源程序、在线权重、参考时间、离线结果、回归及日志。历史对照见 closing/previous/SUMO.csv。原始外部训练轨迹不随包提供 |
| 310 条失效 | exit4/diagnosis310.csv 与 proof.csv。best 是实际尝试中前后动态余量最小值最大的时刻，last 是最后一次 L4 检查。gapB、gapF 是后、前净距，slack 是相对各自模型门槛的剩余米数，999 代表该侧无车。to_gate 指 3,280 m 起步截止，to_solid 指 3,400 m 实线起点。时间按当时匀速估算。没有可行时刻时 last_open 留空。sent、lost、refused、accepted_blocked 是重复请求数 |
| 两轮试验 | exit4/criteria.md、variant.py、comparison.csv、exits_all.csv、changes.csv。audit 对应 P3 同轨迹复算。每轮仅高需求两种子两组。comparison 中 lo、hi 是错过率上下界，单位为百分数。P4A 的未知结局不得计作成功 |
| 新接口核查 | exit4/link_vs_p3.csv 为跨实现 18×12，summary/Link/replay.csv 为接口内 3×12。tree 文件剔除机器计时。switch_test.csv 为 4,000 档 760101 八组联调，首尾两组复用 Link。状态轨迹相同仍保留八行 |
| 后续运行 | exit4/stage2_340.csv 是运行索引，原参数见 exit4/plan76b/runs.csv。按 run_id 连接。只计一次 ORG。B02 需读取 case、l3_rule 和 l3_gain，B03 读取 planner。Link1 暂不支持这两个专项的完整算法 |

## 独立复跑

Windows x64、.NET Framework 4、Python 3.12、PyTorch CPU、NumPy。建议短路径解压，保留几十 GB 余量。先按 SHA256SUMS.txt 检查文件。每次在空工作目录复制输入和代码，保留归档只读。原 P3 见 closing/readme.md。新接口的最小复跑如下，在解压根目录执行。复跑目录与 exit4 分开，避免重复覆盖证据。

```powershell
New-Item -ItemType Directory replay | Out-Null
Copy-Item -Path exit4/*.py,exit4/*.cs,exit4/weights,exit4/plan76b,exit4/expected.csv,exit4/scale.csv -Destination replay -Recurse
Set-Location replay
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
New-Item -ItemType Directory Link,Link_replay,smoke | Out-Null
python -B prepare.py
python -B switch.py
python -B compile.py
python -B batch.py Link
if ($LASTEXITCODE -ne 0) {throw 'Check pilot logs'}
python -B sweep.py Link
python -B deep.py Link
python -B summarize.py Link ../closing/ref3 step.cs
python -B plan76b/check_plan.py summary/Link/results.csv PILOT
python -B smoke.py
python -B handoff.py
```

以上流程从预约生成器再生同输入。独立模型直接读取 CSV 并用程序内几何，未调用 SUMO 积分。若要重建 L4 专项，先在另一工作副本中重建 closing/P3 全部原日志和逐帧数据，再从相邻 replay 目录分别运行 instrument.py、variant.py A、variant.py B。每次生成源码后重新运行 compile.py，再执行 `python -B -c "import engine,probe" audit 3000 7 8 16 17`，后两次将 audit 替换为 A、B。依次执行 diagnose.py、compare.py，提前通过 deep.py Link 构建深度复核器。索引 7、8、16、17 从零开始，对应表中 8、9、17、18。未经重新核对不得把最后生成的候选当成新接口使用。原始逐帧二进制及全部搜索日志保留在运行目录，包内提供摘要、关键记录和复跑源码。
