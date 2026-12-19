# 6.2 复跑和取证

[报告](README.md) · [移交清单](handoff.md) · [测试](tests.txt) · [复跑摘要](results/repeat.json) · [计时](results/timing.json)

## 完整复跑

使用 Windows x64、Python 3.14.6、NumPy 2.5.1、SUMO 1.24.0 及其 libsumocs 接口。SUMO_HOME 指向安装目录，需有 .NET Framework 4 64 位 csc 和 SUMO 的 C# 接口源码。保留 Python 断言。从仓库根目录运行。每个输出目录必须为新路径，已有目录请换名。原始 FCD、周期全状态和编译文件只保存在本地。

以下命令以新路径重建全部结果。若已有 6.1 对应的六组 guard 原始 FCD，可以复用并省去第一条命令，复核器会核对归档中的六个输入与轨迹摘要集合。

```powershell
python -B stage6/rev61/traffic61.py work/recheck62/base --jobs 2
python -B stage6/rev62/run62.py --out work/recheck62/A --jobs 2
python -B stage6/rev62/run62.py --out work/recheck62/B --jobs 2
python -B stage6/rev62/measure62.py --root work/recheck62/A --baseline work/recheck62/base --out work/recheck62/audit
python -B stage6/rev62/measure62.py --root work/recheck62/B --out work/recheck62/auditB
python -B stage6/rev62/local62.py --out work/recheck62/L3
python -B stage6/rev62/local62.py --out work/recheck62/L4
python -B stage6/rev62/handoff62.py --root work/recheck62 --out work/recheck62/report
python -B stage6/rev62/diagnose62.py --root work/recheck62/A --out work/recheck62/replay
python -B stage6/rev62/test62.py -v
```

本次实跑使用 work/s62，前三组开发配置两轮在 A 和 B，补充确定性关闭预调速的配置 DET0 使用 --extra 在 C 和 D 另跑两轮。合并后的默认入口一次运行四个配置。各配置运行前保存独立配置摘要，补跑未修改前三组有效配置。归档内的 6.1 反例来自本机 netC 的原始 FCD，经 SHA256 复核。诊断输出 minimum_risk.json 另列于结果目录。实际耗时与机器负载相关。

## 执行与安全

1. 每次实测队列保留 ID、车长、类型、位置、速度、间距、预计到达、队首资格和版本。原 5.2 的 allow_execution 仍为 false，搜索资格不直接授权执行，外层另核车辆类型和在队位置。仅次车等待且符合约束时预调速，请求加速度范围为 −3.5 至 +1 m/s²。获权后按当前车对重选。
2. 上游从 −100 m 开始观察，队首在 R 段计算制动余量，仍由 SUMO 跟驰。进入 A 段后，横移前对立即停车、保持一周期再停车及 SUMO 平均加速度反馈进行筛查。预留 2 m 加 2.8 s 速度行程，过低时降低目标速度。原生入网未设置拒绝器。横移一旦由 SUMO 开始，只延续速度控制，不宣称横向轨迹可控。
3. 以实际 0.2 s 周期反馈闭合五步历史，交互组对目标人驾后车采用 4.1 响应模型。偏好更新使用实测速度序列均值重构接近动作，非已标定的真实驾驶意图。用于预测的模式在此仅影响延后阶段的接近评分，不能绕开换道安全检查。
4. requests.csv 中 speed_api、lane_api 记录调用是否正常返回。sumo_accepted 仅表示相应 API 调用无异常。speed_match 检查下一步实测与请求差值是否在 0.00001 m/s 以内。release 的 −1 表示归还速度控制权，不计入请求分母。换道的 lateral_onset 是下一步是否出现偏移，change_reason 为 4 s 内观测到的换道原因，重复请求可能指向同一事件。traci_ids 以 ID 去重。独立内部仲裁和紧急覆盖次数不可直接恢复，标为 unchecked。未把所有速度偏差归为紧急覆盖。
5. 控制周期编号 n 比该帧 FCD 的 tick 大 1。事件起止以 0.2 s 为单位，局部轨迹以 0.1 s 为单位。诊断文件中 dropped.at 是从同一仿真原点换算的局部物理步，属于预测失效时刻。MRM 为求解器在该周期找不到已验证的处置轨迹，后续仍随访，绝不将最终到达作为该周期安全通过的证明。
6. 路网碰撞取 SUMO 文件。研究方向按实际横向投影检查纵向净距、2 m 和动态阈值 2 + 0.36v后 + 1.2max(0,v后−v前)。ramp 指 6.1 原范围内涉及匝道来源的车对，extended 为原范围之外的匝道相关车对，main 为研究方向纯主路车对。反向车参与守恒与 SUMO 碰撞核验，不参与该动态阈值检查。sweep 在相邻采样端点估算轴对齐包络并扣除 0.08 m，仅作预警。未验证全网步间连续安全界。
7. 计时分列 SUMO 步进、求解及滚动复核、余量筛查、决策和循环墙钟。求解器的硬约束筛查嵌入滚动预测，未分拆成独立耗时。wall 是相邻命令写出之间的时间，首周期用步进加决策近似。两轮 24 个运行中最大决策耗时 23.61 ms 以内，循环墙钟最大 70.77 ms 以内。不据此保证真实系统硬实时性。

## 复核边界

每个开发配置两轮比较输入、实际权限、逐周期状态摘要、队列、动作、车辆、响应更新、安全事件和原始 FCD 车辆行摘要。旧版局部样例的 guard 和 broad 摘要还与封存值核对。35 项测试由 14 项 6.0、11 项 6.1、10 项 6.2 测试组成。实际运行结果的安全门独立于软件测试。

本轮仅登记部分权限开发策略，单列入网等待，保留原生安全限制，确认种子未使用。B0 至 B7 单独登记，未实现的配置没有运行结果。
