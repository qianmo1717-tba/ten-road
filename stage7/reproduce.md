# 7.0 复算、权限与样本说明

[主报告](README.md) · [开发登记](protocol.md) · [6.2 仿真环境和安全口径](../stage6/rev62/reproduce.md)

## 1　从仓库复算

使用 Windows x64、Python 3.14.6、NumPy 2.5.1，保留断言，从仓库根目录运行。以下测试在临时目录从公开压缩包复算台账、局部配对和清空补测并逐字节核对。测试用的虚构三元组不落入研究记录。新目录名可自选。

```powershell
python -B stage7/check7.py -v
python -B stage6/rev62/test62.py -v
```

重新生成原始试验还需 SUMO 1.24.0、libsumocs 和 .NET 编译器，按 6.2 说明准备并重建 work/s62 的 A 和 audit。DET0 如曾单跑也可在 C。原始 4.1 复算需本地合法取得的 exiD，按第四阶段脚本生成 work/s4/E2.jsonl 和 work/s41/E3.jsonl。脚本核对第四阶段输入摘要，仓库仅发布聚合数据。

```powershell
New-Item -ItemType Directory work/recheck70/report
python -B stage7/network7.py work/recheck70/net --jobs 3
python -B stage7/capacity7.py work/recheck70/cap
python -B stage7/clear7.py work/recheck70/long work/recheck70/cap
python -B stage7/audit7.py work/recheck70/report work/recheck70/net work/s62 work/recheck70/cap
python -B stage7/followup7.py work/recheck70/report work/recheck70/long
python -B stage7/predict7.py work/recheck70/report
python -B stage7/local7.py work/recheck70/local
python -B stage7/summary7.py work/recheck70/report work/recheck70/local
python -B stage7/competition7.py work/recheck70/report
python -B stage7/figures7.py work/recheck70/report
```

原始轨迹只留在本地。本轮目录依次为 work/s70、work/s70capacity、work/s70clear、work/s70replay。各次 FCD 在运行目录下 v53_step 的子目录里。扩展需求使用 stress5400 模板名，实际需求以外层 scan 编号及预约数为准。复跑时计时随机器负载变化。新归档包含时间记录，应比较对应车辆、命令、轨迹行摘要和失败指标。

## 2　7B 配置对照

|身份|实际入口与信息|权限与计算|用途和边界|
|---|---|---|---|
|B0|network7 的 B0native，原生跟驰、换道|无外部请求，SUMO 自主|常规系统参照，单列，不能替代同权限对照|
|B1|6.2 DET0，实测局部状态、匀速预测与滚动规划|路网公共约束|开发确定性组，P3_AP 映射待核|
|B2|B2prob，4.1 KYLA 概率去掉偏好项|路网公共约束|接近评分消融，不做偏好更新|
|B3|B3binary，按无偏好 Y 概率 ≥0.5 判让行，否则选最大非 Y 分支|路网公共约束|二值决策简化版，无独立意图训练|
|B4|local7 的 B4，连续角度积分，保留安全可行的匀速接近|局部公共约束|被动对照，匀速不可行时才选择其他安全动作|
|B5|同脚本 B5，允许最优接近动作|局部公共约束|与 B4 同候选和观测，fixed 只冻结偏好更新|
|B6|完整多模式控制设计见 6.2 protocol，开发近似 NO_PRE62|路网公共约束|只在延后接近时使用交互期望评分，缺少完整分支控制和正式 FULL_AP 绑定|
|B7|local7 的 B7，额外获得合成世界的真实让行倾向和响应规则|局部公共约束|不读取未来随机数，不参与排名。真值是合成倾向，不能作为 SVO 角度|

**路网公共约束。** 固定主路、反向各五车道，单向匝道。主路货车抽样概率 50%，匝道 15%，自动化 20%。背景按 V5.3 八类配置，反向使用主路同类车辆，种子偏移 200000。匝道种子偏移 100000。0.2 s 周期，单周期计算预算 200 ms，三种目标速度偏移 −1、0、+1 m/s。仅自动驾驶匝道队首可申请调速和横移，不控制主路、匝道后车或入口放行。保留 SUMO 安全和自主换道。仅预调速消融开放次车调速。B1、B6 开发近似的入网机制、权限、供给、安全层、实际 speedMode 31 和 laneChangeMode 1621 一致，预算相同。两者均未核到第四版控制器的源码映射、策略完整性及执行等价记录。正式对应未完成。配置见 [机器可读配置](results/config.json)、[6.2 基础](../stage6/rev62/config62.py)、[新增参数](network7.py) 和每次 manifest 的配置摘要。

BIAS 将接近评估中的目标后车向前偏移 2 m，距离不足 2 m 时放弃该次建议，其他安全计算仍用实测。LAG 使用 0.4 s 前同车对的速度偏移，在当前帧重新限幅，无可用旧建议则退回原调速。它没有给整车传感或制动加延迟。CAP 两组仅将 D 段五道限速改为 15 m/s。B2 和 B3 的结果只能检验接近层。本轮未标定真实主路驾驶人分布。

**局部公共约束。** 沿用 5.1 局部数值环境及 4.1 可行性掩码。在 0、1 s 枚举保持、+1、−1.5、−3 m/s²，观测随机缺失率 15%。0–60° 每 5° 做梯形求积，初始均匀。仅用闭合观察更新后验，第一秒更新才可能改变后续接近动作。2 s 起复查 9 个可启动时刻，相邻两个时刻可行才形成窗口，横移 3 s，最迟 6.6 s 完成，关闭额外调速补救。计候选预算，无硬实时保证。被动与主动共用随机数，行为抽样由环境独立完成。B7 仅额外读取该环境的合成潜变量。局部完成由离散轨迹终点计数，不等于路网成功。

## 3　记录和统计

- 每个路网压缩包保存预约 ID、类别、到达时刻、实际车道、断面时刻、请求与执行、异常、失败、配置及校验值。原 24 次见 [6.2 归档](../stage6/rev62/results)。新 26 次以 stress 或 scan 开头，6 次补测以 long 开头。主路 M、匝道 R、反向 B 分开记账。FCD tick 除以 5 得秒。主路 delay 为整批预约车辆全程 timeLoss 均值，waitM 和 waitR 为累计入网等待秒数。空白不代表零。
- slow 表按实际车道记录研究方向主路车在 U、A、T 段单步减速至少 0.6 m/s 的车次，brake_0 为最外侧，brake_4 为最内侧，brake_-1 为匝道。慢车阈值和斜率见登记。动态事件按 6.2 连续车对和范围计段，阈值为 2 + 0.36v后 + 1.2 max(0, v后−v前) 米。未覆盖反向动态阈值和完整步间安全。未立即横移不等于 API 拒绝。
- 原始 1,020 s 有三对缺失完整延误，在 pairs 中保留 incomplete。long 仅延至 1,500 s，核对全部原 FCD 车辆行 SHA256、输入、断面、预约车队与存量后另列 clear_pairs。不得当成新增独立样本。gate 文件记录原截止时刻的未完成项。
- local.zip 保存逐场景结果及本地轨迹校验值。realized 记录事后反推的环境模式，observed 为控制器观察，不能互换。starts 为不同可用启动时刻数，changed 为启动时车对相对初态变化，mismatch 为计划与实测启动车对错配。rejected 是单个启动时刻被拒次数。brake 为固定目标车前两秒逐步速度下降正部之和，单位 m/s。overlap 为任意两车在离散帧内矩形相交，first_hit 记录步号与车辆。分层三位依次为货车、邻车靠近、竞争切入。roomy 为发现背景重叠后将前车固定在目标车前 60 m 的补测。
- confirm7.py 接收含 protocol 与 rows 的 JSON。字段样例见 check7.py 的 mock，仅展示统计接口。注册表须在独立批运行前存证，提供历史使用号、工况、版本与逐对审计依据，经人工复核再传入。程序校验登记、数量、配对和安全标志，调用 [paired62.py](../stage6/rev62/paired62.py) 的共同重抽样，不能凭布尔字段证明来源真实。正式尚无输入，不生成区间。
