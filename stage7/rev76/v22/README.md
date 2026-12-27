# 十车道第二阶段 2.2 复核入口

本包为开发性机制分析。原题为《考虑异质性社会价值取向的高速合流区自动驾驶车辆汇入控制模型》。Link1 与 Link2 不回写。此包与单独的 HTML 报告、逐对 CSV 相配套。运行号必须使用 study_id 或 group＋分支。run_id 和 batch 是 Link2 来源索引，来源名称里的 UNIF 不表示新实验群体。新环境用 world22 或 world 表示。

## 先看哪些文件

- protocol.md 记录首跑前的取样、分支规则、指标和限制。实验已阅读既有开发结果，未独立预注册。
- tables/runs.csv 为全体主运行。keep 为保持，far / near 指删去对应的唯一一条请求。keep 在两个对照中只物理运行一次。原预约、分母和模型哈希随运行保存。
- tables/causal_display.csv 每行一对保持减撤去。target_L 为请求车预约至完全汇入的截尾耗时差，L 为全部入口 AP 的等权耗时差，Q、W、E 为原主线与出口指标之差。E_low、E_high 为原窗口两组极限界，E_final 为延长追访差。keep_use10、drop_use10 分别为两分支 10 秒内使用原 F/P 标识，use10 为其差。hold 指原车对的瞬时动态余量连续至少 1 秒非负。P 为空代表无前车。速度、空间与跟踪时刻的 2、10、100、300 后缀对应 0.2、1、10、30 秒，use、formed、hold、pending_s 和 slow 的后缀直接为秒。空间为原前后车纵向净空间，即使后来车序变更也按原标识跟踪，缺前车留空。effective 表示保持分支调速低于原跟驰加速度，physical 表示 F 在 0.2 秒后的分支速度差超过 1e-5 m/s。takeover 表示同秒另一条请求对同一 F 发出调速。
- arms_display 为每条分支局部值，trace_display 是事件快照。prefix 是含干预时刻的原始状态前缀摘要。reproduced 核对原 Link2。safety 来自每次在线统计和独立逐帧扫描。followup、extended、exit_rates 是逐车追访、延长回放校验及分母对照。原截止时点保持不变。inventory 是原始数据逐文件 SHA-256 索引。
- worlds 与 response_bands 是偏好生成和采纳的核查。baseline_display 是各背景总体效果。distribution_pairs、distribution_ci 比较同种子不同群体背景，样本仍来自各自闭环。paired_ci 按需求、群体、位置分别重抽。clustered_ci 先将同一种子三个群体等权平均。不能把三个群体或两种位置当作独立重复。same_event 只核对跨背景的事件标识，不能直接等同于相同状态。
- bounds、possible 复核旧版 B03 共同候选下响应概率可改变首步的宽松上限。stage3_grid 为只读交接表，列 A 和 D 分别复用 C2 与 C3。未传递新偏好真值，未运行第三阶段。
- CSV 中 *_display 将 q 改为 demand、p 改为 accept_probability，以便不区分大小写的工具读取。部分统计表保留原始 q 和 Q，其中小写 q 为需求，大写 Q 为主线直行量。tables 内提供复核所需的原始列文件。
- 冻结版本的原 600 秒指标与追访结局分别保存。不存在正式独立样本。图表使用等权种子，观察频数用事件计数，不做现场推广。

## 复核与复现

1. 摘要再分析可在任意副本用 Python 3.12 执行。安装 numpy、matplotlib、markdown、beautifulsoup4，图表使用 Microsoft YaHei。目录结构为工作区/v22、工作区/outputs。进入 v22，在相邻的空 outputs 目录就绪后执行 python plots22.py 再 python report22.py。版本摘要与成员清单见 release.json 和 hashes.csv。
2. 逐帧复现请在空白副本中执行，勿覆盖原数据。Windows x64、.NET Framework 4 的 csc、CPU PyTorch、NumPy，设置 OMP_NUM_THREADS、MKL_NUM_THREADS、OPENBLAS_NUM_THREADS 为 1，PYTHONUTF8 为 1。复制本包 v22 代码和配置，在同级放置冻结 v21 的 requests、results、main、outputs 所指的原始数据。源工作区中各版共用上级 outputs。本包不附带大型原始轨迹，缺失时可用 Link2 冻结程序恢复相应数据，若哈希不合必须复核。v21 对照中需读取原 111 同质匹配的二十个完整状态文件和旧 B03 TREE 的十个共同候选日志。原计划文件中的 PLANNED 代表原模板。
3. 新复现实验不要复制已有 raw、tables、extra、buffer 输出目录。python build.py 后执行 python common.py 复核首例，再 python batch22.py。由 Probe.cs 而非旧版 VORG.cs 驱动新仿真，二者差异由 build.py 生成。程序检查首种子背景是否复现冻结状态，核对干预前轨迹后才跑整组。运行时间与自然超时受机器负载影响，应保留每次尝试。
4. 顺序执行 python events22.py、python world22.py、python follow22.py、python gate22.py、python stats22.py、python validate.py、python plots22.py、python report22.py。实际运行中部分步骤边生成边审计，catchup.py 只用于加速独立追访。第一批比对字段名报错保留在 first_audit_error.log 和 batch22_initial.txt。
5. 人工后车采纳规则使用执行方案教学式的中心化变体。隐藏参数与决策器隔离在计算路径上，代码和审计文件保留完整真值，未实施进程级权限隔离。全体 S3 采纳按 10 秒桶内的同一 F 共用随机数。该假设没有真实回执标定。

