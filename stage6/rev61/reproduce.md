# 6.1 复跑与数据口径

[结论](README.md) · [测试记录](tests.txt) · [文件校验值](SHA256.txt)

## 环境和入口

在仓库根目录运行，使用 Windows x64、Python 3.14.6、NumPy 2.5.1、Eclipse SUMO 1.24.0。依赖仓库原有的 stage4、stage5、stage6、V5 和 study。SUMO_HOME 指向 SUMO 安装目录，需包含 bin 中的 libsumocs 和 include 中的 Eclipse.Sumo.Libsumo C# 接口。网络脚本用系统 .NET Framework 4 的 64 位 csc 编译本地适配器，借助标准输入输出逐周期同步。无需启动 TCP 服务。每条命令单独运行，不关闭 Python 断言。选择不存在的输出目录，重复试验更换目录名。

```powershell
python -B -m unittest discover -s stage6 -v
python -B stage6/rev61/test_local.py -v
python -B stage6/rev61/test_network.py -v
python -B stage6/rev61/experiments.py work/recheck61/localA
python -B stage6/rev61/experiments.py work/recheck61/localB --repeat
python -B stage6/rev61/verify61.py work/recheck61/localA work/recheck61/localB
python -B stage6/rev61/traffic61.py work/recheck61/netA --jobs 3 --legacy
python -B stage6/rev61/audit_net.py work/recheck61/netA
python -B stage6/rev61/traffic61.py work/recheck61/netB --jobs 3
python -B stage6/rev61/audit_net.py work/recheck61/netB
python -B stage6/rev61/check_network.py work/recheck61/netA work/recheck61/netB
```

如只需复现晚切入，在仓库根目录运行以下命令。详细帧也可从首次运行目录的 raw/late_cut_61.json.gz 读取。

```powershell
python -B -c "import sys; sys.path.insert(0,'stage6/rev61'); from local import run; d=run(dict(name='late_cut',seed=3,cut=36)); print(d['cycles'][8], d['summary']['ledger'])"
```

## 局部控制

[求解器](guard.py) 复用 [6.0 模型](../model.md) 的积分、轨迹、车身几何、动态净距、10 s 预测和 200 ms 预算。[执行器](local.py) 继承 6.0 局部时钟和观测逻辑。新增邻车首次可见时刻与切入时刻分离的夹具。策略只接收当前观测和已经启动的横移，不接收未来注入时间。窗口开放时间由夹具事先给定。

[试验入口](experiments.py) 检查 6.0 和 5.2 冻结文件及 91 个旧摘要。每个样例运行 60、broad、61 三个配置。60 代表原控制器，broad 与 61 仅在预警触发限制的条件上不同。复跑只需 61。[复核](verify61.py) 读取两轮压缩日志，对比全部物理帧、决策及逐车去向，按两点高斯积分独立复算 19,264 份执行回执，最大绝对误差 5.69×10⁻¹⁴ 以内。9,432 个控制周期首轮 P95 为 16.19 ms、最大 163.28 ms，复跑 P95 为 15.54 ms、最大 69.16 ms。两轮超过 200 ms 均为 0。注入故障另计，计时不含磁盘、仿真推进及外部感知。

- paired.csv 的 original 为原 91 例，unseen 为 12 个突现时刻，observable 为 12 个可见样例，upstream 为 13 个上游重建。名称中的 None 表示车辆保持邻道。时间字段与 trace.csv 使用 0.1 s 步号。main_loss 是相对无匝道车主路位移损失，单位 m。no_return 仅在选中继续的控制点计数，表示枚举的撤回方案均未通过。
- vehicles.csv 逐车保留未入网、未汇入、未过线及截断标识。failures.json 保留所有 6.1 首次失败。局部 digest 不含求解耗时。trace.csv 的 ideal_m 为连续模型停车余量，feedback_delay_m 为保持一周期再离散停车的余量。原始日志在各自的 raw 目录内。

## SUMO 权限及复核

[路网生成](network.py) 读取 V5 归档和 V5.3 step 车型参数。反向 B 方向种子为研究方向种子加 200000，只使用独立主路序列。核验配对时检查五个输入的摘要，完整双向需求以 flow.rou.xml 为准，demand.csv 沿用 V5.3 研究方向口径。主路货车抽样率 50%，匝道 15%，自动化抽样率均为 20%。所有参数均为开发设定。

| 项目 | native | legacy | guard |
|---|---|---|---|
| 需求、路网、入口、下游供给 | 相同 | 相同 | 相同 |
| 车辆控制权限 | SUMO 自主 | 自动驾驶匝道队首速度和换道请求 | 与 legacy 相同 |
| 制动判据 | SUMO 原生 | 局部末加速度模型 | 同时检查周期平均加速度反馈模型 |
| 横移执行及跟驰限幅 | SUMO | SUMO | SUMO |
| 后车预调速、直接主路控制、SVO 在线更新 | 无 | 无 | 无 |

[适配器](Bridge.cs) 每 0.2 s 从 libsumo 获取实际车道、前保险杠位置、速度、加速度及横向坐标。[请求逻辑](traffic61.py) 将纵向坐标换算为相对加速段起点的质心位置。只处理匝道上游 100 m 以内及加速车道中的队首，限定自动驾驶车、尚未发过换道请求且横向仍居中。选取主路最近前后车、65 m 内相邻道及 50 m 内匝道邻车。初始观测超出局部加速度范围、缺少双侧车对、已开始横移等状态保留原生控制。旧速度请求不再适用时释放，换道请求持续 0.2 s。未关闭 SUMO 自身安全限制。路网试验没有使用 5.2 未来提议，也没有将每辆车强制吸附到计划位置。

反馈模型将两个 0.1 s 加加速度积分步得到的末速度作为下一次速度请求，按两端速度均值更新位移，以速度差除以 0.2 s 作为下次观测加速度。先保持一次更新再制动，任一模型余量不足 2 m 就优先制动。实际速度可能受原生安全限制。short_steps 与 feedback_short 分别统计发出制动请求时按原模型与反馈模型立即制动仍不足的步数。超出模型范围时未计算，不能将空值视为通过。

[路网核验](audit_net.py) 按 FCD 0.2 s 采样，以车辆实际横向投影相交为前提。检查研究方向 U 末 250 m、R、A、T 和 D 前 150 m 内至少一方来自匝道的车对。按纵向质心差减半车长和求净距。动态阈值为 2 + 0.36 倍后车速度 + 1.2 倍正闭合速度，采用与局部模型一致的纵向规则。步数按每类每步去重，事件按车对连续命中合并。SUMO 碰撞文件另计全网。未核算路网步间连续安全界、全体纯主路车对动态阈值或实车旋转包络。

- network.csv 中 M、R、B 对应主路、匝道、反向。D 计数为 [120,720) s 内首次到达 D 边 500 m 的车辆。entry_s 是同来源累计发车延迟。slow10 是首次占用外侧主路前在加速段最后 30 m 连续低于 1 m/s 至少 10 s 的车辆数。static_cars 按相邻两帧均为零速且横向移动超过 0.002 m 计，范围限匝道至外侧主路中心。与整段静止的口径不同。
- ramp.csv 记录计划、入网、首次占用、完全脱离、过断面及到达。FCD 的 tick 从 0 开始，适配器的 n 从 1 开始，两者同一帧满足 n = tick + 1。request_tick 使用 n，实际变道时刻单位为秒。replay.json 收录最终方案的换道请求及速度偏差，只有变道原因包含 traci 才记为带请求标记。network.json 记录输入和 FCD 车辆行摘要、首次违规、计时及首个失败样例。
- [重复运行核验](check_network.py) 对比六对 native / guard 的逐车台账、汇总、原始 FCD 车辆行摘要和剔除计时后的逐次动作。另保留 6 次 legacy 对照。static.csv 提供两个静止横移反例的 FCD 实测与同周期指令。路网计时只覆盖读取单帧文本后的解析、筛查、求解及写出请求，未覆盖 SUMO 步进和完整通讯延迟。

所有原始 FCD、仿真缓存、编译产物、运行目录仅留本地。公开文件仅含源码、参数、开发结果、校验和与复跑说明。
