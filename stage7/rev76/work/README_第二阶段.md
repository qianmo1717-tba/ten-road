# 7.6 第二阶段开发证据

先读 02_策略与控制对照.md。tables/results.csv 是 340 行主表，raw 内按块保存逐次汇总。status=COMPLETE 只说明达到仿真结束时间，flag=clear 表示未触发检查项。原版三批检查输出见 tables 下的 ORG_check.log、L3_check.log、CTRL_check.log。65 行标记保存在 flagged.csv，未决与超时分别看 unresolved.csv、timeout_replay.csv 和 snapshots.csv，按 run_id、id、t 连接。E 为明确错过率，E_hi 含未决，差值 E_min、E_max 反映对照两侧不同未知归类。contrasts.csv 中各指标的 _lower、_upper 是配对重抽区间。sensitivity_ 前缀标记独立敏感性表，整块使用复跑，绝不覆盖主表。

## 证据路径

本机工作根目录为 <rev76>/work。原始逐帧在 raw/<run_id>/attempt_01/states.bin，按每 0.1 秒一帧，小端 int32 车辆数，随后每车 int32 索引、三个 float32 的 x/y/v、一个 byte 车道。索引连接 cars.csv。replay 为四块复跑。regression 记录首次回归启动器错误，regression2 是修复退出码检查后的回归，23 项可比摘要相同。setup.log 保留首次缺少历史文件的记录，setup2.log 记录按交接包复核。历史 SUMO 在 SUMO.csv。

同级 outputs 目录包含按批次拆分的原始 CSV、JSON、日志压缩包。解压到同一证据根目录恢复相对路径，逐帧二进制仅留本机，manifest 文件逐项给出 SHA-256 和字节数。输入按主线需求_种子_入口需求存放 requests。第一阶段脚本 start.py 仍传入 XML 占位，独立模型仅读预约 CSV 和内置几何。未请求外部仓库提交。

## 复跑

使用 Windows x64、.NET Framework 4、Python 3.12.7、NumPy 1.26.4、PyTorch 2.12.0 CPU 和 matplotlib。在全新空目录解压源码包，仅复制程序、plan76b、weights、requests、冻结文件及 reference.csv 至新的短路径工作副本。不要把已归档的 raw、replay、tables、summary 或 regression 文件夹放入复跑目录。按下列顺序运行，每步检查输出。

```powershell
$env:PYTHONUTF8='1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
python -B plan76b/check_plan.py
python -B compile.py
& "$env:WINDIR/Microsoft.NET/Framework64/v4.0.30319/csc.exe" /nologo /warn:0 /o+ /platform:x64 /out:model/deep.exe deep.cs
python -B special.py L3
python -B special.py CTRL
python -B regress.py
python -B launch.py ORG-3000-1761001
python -B audit.py ORG-3000-1761001
python -B crosscheck.py ORG-3000-1761001
```

首块复核通过后分批执行。先看各块输出和 holds.txt，脚本会记录并隔离异常块，其他独立块可继续。超过 200 毫秒的动作会改变实际轨迹，机器负载会影响复现。对新的异常需按实际记录检查，不能把历史复跑表照搬到新一轮。

```powershell
python -B batch2.py ORG raw 4
python -B batch2.py L3 raw 3
python -B ctrlbatch.py
python -B repeat.py
python -B finalize.py
python -B figures.py
```

repeat.py 等待主批完整后复跑超时块。finalize.py 的 close 函数按原检查器的标记逐行核对，进程成功只表示复核结果与已报告标记相符。sensitivity.py 和 package2.py 含本轮记录数断言，只用于本轮归档。原始 B01 代码为 step.cs，B02、B03 分支分别为 L3.cs 和 CTRL.cs，可用 special.py、planner.py 和两个 part 文件从 step.cs 重建。历史源码中的 P3.Link1 代价代理、顺序裁决以及未独立验证退路等限制详见报告。
