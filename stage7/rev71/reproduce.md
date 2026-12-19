# 7.1　实现核验与复算

[主报告](README.md) · [配对表](results/pairs.csv) · [安全与确认状态](results/gate.json)

## 版本边界

7.0 公开提交为 [0425249](https://github.com/qianmo1717-tba/ten-road/commit/04252495342517318cf0c6b3e918565ebf90159a)。所有新增脚本和结果均在本目录。7.1 是读取 7.0 结果后的开发探索。61101、61102 和本地局部编号 710000–711023 均排除于确认。7.0 的 exiD 留出段及统计阈值保持不变。

## 第四版实现核验

按《技术方案第四版》第 4.11 节、第十一轮运行快照 a10794259adac1 和《05_关键源码只读文本》中的函数逐项对照。原件及其运行环境不作为公开依赖。下表为静态源码核验，未重建第四版执行环境，无法给出跨平台输出等价证明。

|核验点|第十一轮源代码行为|7.1 实际入口与判断|
|---|---|---|
|P3_AP|round11_control.py 的 plan 进入 P3 路径，每隔 10 个原时间步调用 merge_exp.game.decide 的 deterministic 策略，决定尝试汇入或保持减速|CV71 使用当前车速推演、接近代价和 6.1 的 solve。搜索器、重算周期及失败分支不相同，拒绝绑定 P3_AP|
|FULL_AP|round11_policy.py 的 Policy.rank 对可移动车对进行预测和分支补救计算，结合 update 和 observe 传递反馈|POST71 在延后接近且满足条件时，对当前车对的多种响应加权，6.2 负责闭合观测。未执行完整分支补救和跨间隙共同首步优化，拒绝绑定 FULL_AP|
|AP 权限|round11_traffic.py 的 AP 路径对队首之后的车辆逐对计算跟驰和 alignment 目标|7.1 仅允许自动驾驶匝道队首发出速度与横移请求，后车预调速仍关闭。主路、准入和自主换道由 SUMO 负责|
|执行证据|round11_runs.py 对原型样例检查 p3 及更新、预测、补救、发出等调用。历史 FULL_AP 对 TRACK_AP 是另一组比较|本轮核对同输入、命令、实际速度、车道记录、轨迹和个体过线。原型样例通过与正式同权限确认分开处理|

四策略同一批主路、匝道、反向预约，双向各五车道，匝道 480 辆/h。NO_PRE62 调用原接近与控制逻辑。CV71、FIX71、POST71 共享权限和安全层。CV71 匀速预测，FIX71 冻结三点偏好先验，POST71 只用已闭合的观测更新。FIX71 和 POST71 共享响应路径、候选集及动态车对重算。局部模型使用 13 点积分，不能与路网的三点近似混在一起计数。

- [policy71.py](policy71.py) 读取外侧主路邻车。队首位于纵坐标 160 m 前且附近至少有两辆主路车时，按其速度中位数加 2 m/s 设调速参考，下限 5 m/s，保留更严格的原指令。接近动作采用 1.5 s 预测，计算前后净距不足和后车闭合速度惩罚。启动前按 1、1.5、2、3 s 复核后车余量与移入的邻车，不替代原 MPC 和 SUMO 安全判断。
- [local71.py](local71.py) 使用 5.1 的 9 档纵向动作。环境只替换动作字典，保留旧响应分布、扰动和遮失。以主路目标车为参照，内侧 15–45 m 且速差小于 2 m/s 的未占用外侧车道车辆触发两分支。初态 710000–710031 反复用于竞争分组，同位置未切入为附加反例。blind 关闭预判，coast 关闭恢复，fixed 关闭更新，post 启用三项。reselected 表示已完成且非空的末次预测首选与实际启动车对不同，changed 表示初态至启动变化。局部 brake 是前 2 s 固定目标车的累计速度下降量，单位 m/s。
- [reselect71.py](reselect71.py) 为后加的局部诊断，只检验切入组。速度、加速度和离散占用按局部模型限制。恒加速度测试未验证加加速度与实车执行，结果不替换主试验。
- [scan71.py](scan71.py) 保留 6.2 队列检查，将末帧断言由 5,100 改为 7,500，核验首车、权限、顺序和唯一发起者。首批扫描命中旧断言，完整仿真已结束，修正审计步数后从原记录重新核对，未删样。所有策略均为 0.2 s 更新、200 ms 预算，实测模式 31 / 1621。
- [supply71.py](supply71.py) 只移除匝道预约，验证剩余车辆属性与时刻。该组无匝道控制器，未定义项留空。加密 DET0 档 6,750、7,000、7,250，去匝道敏感性和四策略档 6,500、7,000、7,500。所有档均按开发样本报告。

## 统计口径和证据

D 段 500 m 断面在 [120,720) s 内按首次通过计数，流率为 6(M+R)。主路延误按全批预约车辆的 timeLoss 平均，入口累计等待另列。pending720 为预约时间小于 720 s 且实际发车不早于 720 s 的主路车数。按来源对两个端点、入网和离网逐车核对。方向相反的 B 组只参与记账。

安全采用 6.2 原阈值，按 0.2 s 采样。动态净距下限为 2 + 0.36v后 + 1.2 max(0, v后−v前) 米，按车对、范围、连续帧计段，含匝道来源车辆的统计并入扩展区域。静止横移按连续两帧零速度且横向位移超过 0.002 m 等原条件计段。动态与静止事件及最小风险周期统计整个运行。两方向守恒不代表完成反向安全检查。未覆盖完整步间安全。

[extract71.py](extract71.py) 在统计窗内计算研究方向主路车处在 U/A/T 时的指标。至少 5 车低于 5 m/s 记一帧积压，longest_s 取最长连续持续时间。brakes 为相邻帧降速至少 0.6 m/s 的车次，linked 再要求同车同帧出现主路后车与匝道前车的动态净距事件。均为描述性代理。pairs 的 first 按控制周期号和车辆 ID 定位首个不同请求，commands 含释放请求和仅单组出现的请求。配对差值以 POST71 为左侧。所有运行均保留，禁止以缺失或未完成结果填零。

每次路网归档名由 scan、主路需求、种子与策略组成。vehicles.csv 为预约和过线台账，events.csv 为安全事件，summary.json 含分来源守恒和异常周期，diag.json 含 FCD 逐车行摘要及附加指标。控制组另含 requests.csv、approach.json、handoff.json、manifest.json、times.json 和队列核对摘要。原始 FCD、编译器产物与临时工作目录不公开。

## 复算顺序

从仓库根目录、启用断言运行。与 7.0 相同的 Python 3.14.6 和 NumPy 2.5.1 环境可直接复算公开表格、验证 SHA256、权限与负例。

```powershell
python -B stage7/rev71/test71.py -v
python -B stage7/check7.py -v
```

重建实验需要 [6.2 环境](../../stage6/rev62/reproduce.md) 的 SUMO 1.24.0、SUMO_HOME、libsumocs 及 .NET Framework 4 x64 编译器。以下示例在新工作目录复跑，保留原始结果。计时和压缩包摘要可能随负载变化，应比较预约、执行、轨迹行摘要和指标。

```powershell
$w = 'work/recheck71'
New-Item -ItemType Directory $w
python -B stage7/rev71/scan71.py "$w/s71grid"
python -B stage7/rev71/supply71.py "$w/s71supply"
python -B stage7/rev71/scan71.py "$w/s71net" compare
python -B stage7/rev71/local71.py "$w/local"
python -B stage7/rev71/extract71.py $w
python -B stage7/rev71/pack71.py $w "$w/report" "$w/local"
python -B stage7/rev71/reselect71.py "$w/report/reselect.csv"
python -B -c "import sys,pathlib;sys.path.insert(0,'stage7/rev71');import report71 as a;p=pathlib.Path('work/recheck71/report');a.report(p,p)"
```

本轮原始运行位于仓库本地 work 下的 s71grid、s71net、s71supply，附加统计在 s71diag，局部底表在 s71localB。首个局部运行在扩展动作字典时遇到不识别的小幅加速，修复后完整重跑。只有完整批进入发布结果。
