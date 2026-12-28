# B06 复现、诊断与审核说明

本批只运行开发种子 765001–765003，主线 5400 辆/h，26 个工况分别配对 S000 和 S111。两侧都用冻结的 VORG、固定群体 C2 和 TREE。调用 v22/engine.py 的 CPU 推理。入口自动客车为 AP，M4 为组织调度，M5 为车辆规划。本批没有切换成 Probe 中按隐含偏好决定 S3 采纳的环境。不能据此解释 C3 收益。

## 数据入口

- [156 行原计划格式结果](results/results.csv)、[逐次复核](results/runs.csv)、[78 个配对差](results/pairs.csv)、[26 个场景](results/scenarios.csv)、[热图](results/heatmap.svg)。
- [逐 AP 记录](results/ap.csv.gz)、[未决清单](results/unresolved.csv.gz)、[停表时点补查](results/stop_sensitivity.csv)、[回退明细](results/timeouts.csv)、[串行复跑](results/repeat.csv)、[后车位置误差](results/bias.csv)。latency.csv.gz.001 至 .003 是一个 gzip 文件的连续字节块，按编号合并。summary.py 可直接读分卷。
- [原始文件清单](results/inventory.csv.gz)中原始轨迹摘要于各次执行完成后计算。大体积轨迹和过程表留在本机，清单列出的主批文件合计约 49.53 GB。仓库含核心代码、完整运行号、异常及分析账本。原始日志中含机器路径，不上传。首对 BASE 另有可核验的压缩表。
- 以 [当前索引](../current_runs.csv) 追踪执行进度。COMPLETE 表示运行完成。风险标记单列，自动审核未通过。原计划与历史版本保持原样。诊断复跑、单点干预均不计入 724 行分母。

## 执行口径

先读 [原方案](../../work/plan76b/实验执行方案.md) 第 10 节及[事前记录](../replication/protocol.md)。冻结文件逐一检查，基线使用 base.py。其余场景由 [variants.py](variants.py) 从经过校验的 C# 原件生成独立源码并分别编译，配对使用同一预约文件。原文件字节与按文本载入后重新写出的源码换行可能不同，不能仅按策略摘要判断参数变化。

| 试验 | 实现与限制 |
|---|---|
| D、禁跨、加速段 | 出口位置及预告、分流和检测断面随 D 平移。实线向下游延长 300 m。加速段同步移动横移可行边界、停车储备及渐变段，保留接近区交互触发位置。W 沿用冻结基准，D 变化下只作同一几何内的配对解释。 |
| 流量、比例 | 原生成器按工况生成预约。修正 C# 对 240、720 前缀的识别。源中主线和匝道使用各自随机流，跨工况不保证同一车序。AV0 无入口 AP，L 留空。 |
| 后车位置 | 在预测的相对距离、分支成本和 S3 间隙收益处注入 ±2 m。真实位置、车辆身份、物理安全检查保持原值。只测指定观测通道。 |
| 消息 | 覆盖和条件采纳仅改个车请求。授权 AP 送达后按原规则复核，人工车接受概率随设置变化，AT 不参与。延迟试验在原资格检查后将建议排队 0.4 s，复核同车身份及可行性，过期作废。issue 表示下发时刻，速度执行与横移开始另核对日志。不是对整套传感器加延迟。 |
| 限速与步长 | 主线下游 15 m/s，上游预留减速距离。0.05 s 经 60,000 帧独立扫描，保持 10 Hz 历史采样与 0.2 s 控制周期。 |
| 统计 | [600,2400) 预约，600 s 随访。直行 Q 按过线时刻计。E 为确认错过数除全部计划驶出数，E_hi 再计入所有未决。配对最宽范围为 E111−E_hi000 到 E_hi111−E000。该范围反映未决结局，不是置信区间。每个工况三个种子等权，仅报告诊断。 |

## 运行与中断

- stress01 完成 BASE 第一对。b06a 完成 4 对，在 R720 未决结局处暂停。复核越过出口的时点后，未决者留在分母，保留上下界。其余批次允许记录未决后继续独立运行，禁止自动宣告通过。
- b06b 完成 17 对，R240 超时暂停。b06c 的延迟模块编译时队列名冲突，未产生有效延迟仿真，另两对位置误差试验完成。改为独立队列名后 b06d 从缺失块续跑 17 对，A270、A340 超时暂停。b06e 完成 20 对，AV40 超时暂停。检查回退、事件与扫描后，b06f、b06g 分别补齐 11、6 对。时间批次存在并行，不能把日志峰值当作隔离硬件基准。
- 每个有效运行号仅有一条主批结果。出现超时保留并核查回退。串行重做受影响四对，单列到 repeat.csv。A340 的 R00378 在 2998.8 s 时仍未完成汇入，停表时未完成。其预约时刻 2819.03989 s 在统计窗口之后，保留风险记录，没有计入抽样 AP 分母。

## 重建

在 stage3 下使用启用断言的 Python 3.12。仅核对已发布表与热图可执行以下命令，无需本机原始状态。

```powershell
python -B stress/summary.py
python -B stress/plot.py
python -B ../work/plan76b/check_plan.py stress/results/results.csv STRESS
```

第三条按原方案拦截带风险标记的数据。预期 Missing 0、Flags 99、Input mismatches 0，随后报告待复核并以非零状态退出。不得删除标记或修改验收器。

完整运行需要按 [STATUS](../STATUS.md) 恢复依赖。下例在新的 work 根目录重建，保持原始结果目录独立。resume.py 读取同一工作根下已有 b06*/工况_种子/pair.csv，按完整块续跑，因此新工作根中只应放本次复现数据。耗时相关的差异可能改变执行轨迹。

```powershell
python -B stress/base.py WORK/stress01
python -B stress/resume.py WORK/b06new BASE,TRUCK30,R240,R720,EXIT05,EXIT20,AV0,AV40,MSG0_0,MSG0_5,MSG0_10,MSG5_0,MSG5_10,MSG10_0,MSG10_5,MSG10_10,DELAY04,BIASm2,BIASp2,D3800,D4600,SOLID300,A270,A340,DT005,CAP15 765001,765002,765003 1
python -B stress/collect.py WORK REBUILT
python -B stress/repeat.py WORK/repeat
```

若有安全或计时异常，程序完成当前配对并停发后续块，先检查异常。复跑始终与仓库已发布的主批对照。原工作树中执行 summary.py WORK 和 plot.py WORK 可按首次执行的 audit_path 补查停表结果和位置误差。全新重建时须先在独立副本把 REBUILT 作为 stress/results，以匹配本轮 audit_path。含机器信息的构建记录、编译程序、正式种子及第三方原始数据不随本次提交。
