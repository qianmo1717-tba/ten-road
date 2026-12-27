# 十车道 7.6 · 第二阶段 2.1 复核包

本包保留两版，面向开发实验复核。图文结论见独立 HTML。工作区与本包均采用 work、v21 两个同级目录。运行号在两版中会重复，联表必须保留版本。报告中的实验日期为北京时间 2026-12-27。

## 数据入口

- work/tables/results.csv 为 Link1 的 B01、B02、B03 首跑共 340 条。flagged、timeouts、unresolved 保留全部首窗标记。work/manifest_*.csv 对应首轮运行文件。第二阶段首跑原始日志压缩包保留在上级 outputs。
- v21/results/v21_results.csv 为 Link2 的 B01 240 条、B03 40 条。B02 沿用原 60 条，不混入新版。v21_means 是组均值，v21_*_pairs 是逐种子差，v21_contrasts 是配对区间。E、E_hi 是错过率下上界，E_min、E_max 是对照差识别界。check 日志内 HOLD 或 ValueError 为保留原规则后的拒绝结论。
- v21/results/old_ 与 new_ 前缀对应 Link1 和 Link2 的 S3 机制表。time_parts 分解同车耗时，vehicle_pairs 是车辆明细，conversion 为逐运行调速，pooled 与 windows 是整场请求事件的汇总，ap_path 为统计窗内自动客车的分组。zones_mean 是原版按 x 坐标分段的配对均值。old_space 和 new_space 按时刻、F、P 记录全部多方接受事件。rank_audit、losers 与 loser_summary 记录新版排他排序和后续等候。same_target 与 matched_versions 用于辨别请求归属和物理结果变化。
- followup 和 extended_rates 为首轮出口追踪，link2_followup 和 link2_rates 为新版。两版 queue 表按预约、入网、过鼻时间分解。原结局不可覆盖。prefix 和 link2_prefix 是诊断回放截至原结束时间的轨迹摘要。故障注入表为 faults 和 fault21。原始诊断首次出现的额外超时保存在 diag_attempts。
- initial_empty、empty_reasons、empty_match 对应原规划器的无候选复现。choice_audit 是新版逐运行检查，adoption 是最后一个非空候选与实汇车对，shadow_divergence 为同状态影子选择差异，control_difference 为实际轨迹共同车辆时刻的实发差。两张差异表不能直接相除。
- checked 逐运行汇总统计器与独立扫描。files.csv 的相对路径以 v21 为根，覆盖大体积本地运行文件。主运行按 main/运行号/attempt_01 排列，原版回放在 diag，新版延长追访在 extended，专项注入在 fault21，无候选回放在 reject，回归在 pilot 与 verify。每车原始轨迹保留在本机，不嵌入精简包。完整请求链在本机 v21/results/old_S3.csv.gz 和 new_S3.csv.gz，可由 chain.py 重建。
- hashes.csv 对包内除自身以外的每个成员提供 SHA-256。version21.json 固定行为版本和主要依赖摘要。旧版 link_freeze.json 与 plan76b/README.md 为原历史记录，其中的“尚未运行”不代表本次实际状态。

## 复现入口

推荐 Windows x64、.NET Framework 4 编译器，Python 3.12、CPU PyTorch 2.12、NumPy、matplotlib、markdown、beautifulsoup4。限制 OMP、OpenBLAS、MKL 的线程数各为 1，使用 UTF-8。切勿在原实验目录直接重启写入。使用新副本，原始摘要表及 manifests 放在相邻 work 目录。v21 为下述命令的工作目录。计划核验无需安装微观模拟器。

1. python plan76b/check_plan.py ，随后 python plan76b/check_plan.py results/v21_results.csv ORG 。批次改为 CTRL 时请另存输入到空目录，检查器会独占创建指标文件。缺口标记须如实保留。
2. 新空副本建立 requests、results、model 和 tables 目录。python -c "import diagnose21 as d; d.compile_diag()" 编译扫描器和诊断副本。python build21.py 从冻结 step.cs 和 rank.part、shared.part 构建并执行边界测试。
3. 用 python -u run21.py pilot 4 将标准输出保存为 UTF-8 的 pilot.log，确认末行 PILOT PASS。python -u run21.py first 4 后核对首块，然后 python -u run21.py main 4 运行其余整块。运行器会跳过同名块，复现实验要确保目的地为空。机器负载会影响 200 ms 的超时，请保存任何不一致。
4. python extend21.py 按未决逐项延长。先确保 longreq 的生成依赖和输入可用。python fault21.py 重现同车预设延迟。python aligned.py 和 python post.py 复算新版。python insight.py new 分解窗口和等待。python inventory.py、python cross21.py 记录轨迹摘要及跨版本对照。若要复算旧版响应链或跨版比对，须使用原工作区 work/raw、work/requests、v21/diag 等大文件。单独的主结果和对照图不依赖这些轨迹。
5. 旧版诊断入口为 diagnose21.py、original.py、reject.py、chain.py、paired21.py、effect.py、zones.cs、more.py、insight.py old。diagnose21 依赖首轮预约文件，先在副本内按 launch.prepare 生成各块预约。原版诊断中的延迟为记录值注入，回放截断状态不匹配时保留并检查失败，不能替代首跑。
6. 在本包的独立副本中，可直接运行 python display21.py 和 python report21.py 重建图表及报告，预先在 v21 上一级建立空 outputs 目录。报告取值依赖随附原始汇总表，固定段落说明本次取证事实，不能直接移作其他实验的结论。

本次未改变 600 秒随访、200 ms 计时、原出口及 S3 参数。未登记或消耗任何正式种子。

