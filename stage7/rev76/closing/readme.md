# P3 复核索引

本目录给出 7.6 第一阶段开发试跑。三个压缩包可解压到同一空目录，文件按相对路径组织。若逐车表按种子拆包，用 no 关联 data.csv。运行以 Windows x64、.NET Framework 4、Anaconda Python 3.12.7、PyTorch 2.12.0 CPU、NumPy 1.26.4、scikit-learn 1.5.1 为参考。源码包附实际在线权重，仅复跑仿真无需 US-101 原始数据。保留几十 GB 余量，使用短路径。逐帧文件和全部大日志由下列命令重建。未请求上传到外部仓库。

## 复跑

在源码包根目录使用 PowerShell，工作副本与原归档分离。先核对 freeze.json 摘要。测试短跑后检查 diag 下的 stat.csv 和 events.csv。batch.py 首组三次若有警报会停止。若后续批次提前停止，应检查日志，避免对不齐的批次运行 sweep.py。不要在相同目录名上重复运行。

```powershell
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
python -B prepare.py
python -B compile.py
python -B -c "from pathlib import Path;import cases as c;c.regress(Path('.'));c.t02();c.svo()"
python -B test.py mix
python -B aux3.py
python -B free.py emptyroad
New-Item -ItemType Directory rep,rep_replay
python -B batch.py rep
python -B sweep.py rep
python -B deep.py rep
python -B summarize.py rep emptyroad step.cs
python -B plan76b/check_plan.py summary/rep/results.csv PILOT
python -B qa.py rep emptyroad
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /o+ /out:model/verify.exe verify.cs
Get-ChildItem rep\*S111*\*\stat.csv | ForEach-Object { & .\model\verify.exe $_.DirectoryName }
```

运行前若已有 diag/mix_* 或 extras3，改用新的空工作副本。源码包里局部运行的归档位于 evidence，不占用原目录。若机器拥挤导致超过 200 ms，超时控制会改变动作，须留存为新尝试。与 summary/P3/hash.csv 按运行号和文件名比较，tree.csv 的哈希剔除硬件耗时列。P3 采用实际入网车道对应的空路时间，未用首选车道替代。对照程序使用固定 32 种空路组合。输入按原随机种子重建并核对 12 份哈希，seed 与初始来源生成的车号保留。独立模型位置由代码积分，启动参数保留旧 SUMO 文件名占位，未读取其 XML。

## 结果与诊断

- gate.csv、freeze.json 和 scale.csv 记录验收范围、摘要、时钟、P3 参考尺度。正式验证与 240 次 ORG 未启用。scale.csv 的 L、W、E 来自 S000 两种子均值，尚未用来重新拟合 M4。固定的投影代价以 step.cs 为准。
- summary/P3/results.csv 为原计划检查器输入。audit_path 指向重建前本地原始目录。summary/P3/data.csv 每运行一行，groups.csv 是种子等权均值，paired.csv 是同种子 111 减 000。Q_all 为所有过 4700 m 的车，包括错过出口后直行的车。Q 仅主线来源、计划直行。W 按预约到终点计时，600 秒截尾，减同车型、路径、实际来源车道的自由流时间并以零为下界。错过指定终点按 600 秒计。L 为入口 AP 从预约至整车进入 L1 并稳定 1 秒，含入网等待。
- 逐车表中的 preferred_lane 是原预约车道。actual_start_lane 为新规则分道，未入网车为排队车道。request、enter、merge、pass、nose、end 分别为预约、入网、汇入确认、主线检测、计划驶出车越过鼻端、离网时刻，负值表示无记录。conclusion 是仿真结束时去向，sample 才是主指标资格。exit_audit.csv 为全部计划驶出样本，按 4 处预告和 3 处出口坐标记录当前车道及目标，-1 表示无换道。alerts.csv 为错过和未决清单。x=4200 m 通过后一旦进入出口支路则记驶出，W 仍以支路终点计时。cases.py 使用重构 R0009，不冒充原案快照。
- queues.csv 是按实际放行时刻重建的源车道最大队列、结束队列及统计窗流量。lane_type.csv、types.csv 分车种列出主线延误或入口耗时、停车与采纳。stopped_full 含样本在整个仿真中的低速时间，不能单独当作让行时间。S3 调速是否改变执行值由 confirmed.csv 回读相邻帧速度校验，按同秒同车合并。没有真实回执。
- actions.csv 以每次复核或请求计数，status 0 未送达、1 送达未接受、2 接受。S1 连续复核会重复计数，结果码含受阻、丢失、拒绝与换道。S3 只有调速真正约束加速度或实际换道时计一次生效。confirmed.csv 的 seen=1 表示实际帧与发出动作相符。相同仿真时段可能多次收到同一驾驶人的请求，不应当作独立样本。当前 l3.csv 的 protect 使用基于当前货车与低速车数量的保护条件，未标定。extras3 中纯客车转货车的场景只作程序测试。
- P3 实际在线使用 fold 0、种子 11 的融合权重。US-101 车道号与横坐标按相对外侧位置变换。20 帧历史不足时采用解析回退，后备间隙也采用解析项。C2 固定等权，不读隐藏 θ 决策。该版本未用隐藏 θ 调节背景车辆运动。T06 是给定响应类别的离线诊断。matched.csv 中 C1–C4 是在相同历史上按简化等待代价边界作出的选择，非新闭环批次。
- 离线数据另需项目 rev76 的 private/fold0.npz 至 fold2.npz 与 extract.log，按 offline_fix.py 中上级目录关系放置后在独立副本运行该脚本，再运行 blind_model.py。完整数据与其他折模型未打包。原始 14 条冲突仅隔离。previous 的对照结果不计入本轮 18 次，旧 SUMO 全量对照来自此前版本，未对本版做双内核等价声明。
