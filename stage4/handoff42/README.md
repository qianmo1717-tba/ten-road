# 第四阶段 4.2 · 第五阶段接入说明

2026-12-18　[模型 4.1](../rev41/README.md) · [原始评估 4.0](../README.md) · [预测接口](adapter.py) · [JSON Schema](forecast.schema.json) · [合成输入输出](synthetic.json) · [校验清单](SHA256.txt)

**交接结论**　可开始第五阶段的快照重建、候选生成与分支联调。4.2 是接口版本，数值模型仍为 4.1。4.1 改善了纵向让行运动的判别，短时个体 SVO 识别仍缺乏实证支持。所有匝道动作默认禁止执行。尚无独立配对控制结果。

## 一、对修改建议的取舍

| 对应环节 | 4.2 已提供 | 第五阶段仍要完成 |
|---|---|---|
| 5A 动态机会 | 录制内绝对帧、主路目标与匝道车、同帧全部可见车辆、左右邻接与当前切入记录 | 根据每个候选间隙重新选前后车，计算启动窗，检查过期、换序、抢占，去重并保留多重成因 |
| 5B 主动接近 | 明确主路响应路径范围，独立的匝道路径字段、未检查状态和拒绝原因 | 生成保持、温和加速、延后和等待路径，计算横移、可撤回点、中止或停车路径，逐条验证后车保持原速、加速先行、邻道不可用等条件 |
| 5C 两阶段交互 | 同一候选下全部响应概率、假设后验、信息量、续策引用位置，闭窗更新与时间检查 | 选定共同首步，加入可观测证据误差，计算各分支继续、换隙或延后的续策并实际执行 |
| 5D 作用机制 | M0/M1/M2 同快照配对、阈值回归、逐步差异与截止统计工具 | 分离时序效应和响应效应，跟踪首步、首次分歧、横移及通行代价，在独立样本上报告配对效应和区间 |

未采纳把唯一强制响应的概率置零的建议。若仅 K 可行，K 的条件概率为 1，信息增益为 0。若全部不可行，返回 failure、空分支和空路径，不能参与概率加权。只在存在分布时要求合计为 1。

不改 4.0/4.1 的报告及清单，统一从仓库首页链接各版。E1 用于接口核验，E2 和 E3 均已使用，本次未重训或重选参数。未读取个人问卷。5B 需要道路几何、控制限制和下游空间，单靠当前一秒主路响应不能证明可撤回，故保留在第五阶段实现。

## 二、快照与来源

[快照构造](snapshot.py) 使用 4.0 的当前状态及同一时帧的可见车辆表。禁止把 future、cuts、仿真真值、标签、实发结果放进预测输入。原始数据可能经过离线平滑。当前接口限定 25 Hz，其他帧率须先定义采样与观测闭合规则。

- snapshot.ref 记录来源、录制号、帧、目标车、匝道车、模型投影前后车。实测按 (recordingId, trackId) 识别，仿真另加 scenario 和 seed。时间原点为各录制第 0 帧，t_seconds = frame / 25。跨录制不比较帧数。合成示例的所有 ID 均虚构。
- roster 保存当帧全部可见车辆，含本地平面质心坐标和车长宽（m）、航向（度）、速度（m/s）、纵向加速度（m/s²）、原始 laneletIds 和邻接。actor_ids 为目标车原始邻接。0 是有效编号，负哨兵原样保留，并行车列表可以为空。gaps_m 按目标车速度切向投影、扣除两车半长，缺失为 null。与模型 state 的 200 m 未见邻车占位分开。
- competing_entries 仅列已经观测到的事件。E1 脚本从前一帧单占 L 到当前占 O 抽取，可见范围内未按距离筛选。entries_checked 为假时不能断言无切入。现有采样仅每秒起窗，逐帧重建还需调用原始帧，不能由这些查询覆盖全部事件。
- 目标车前后邻接不能直接确定拟汇入车对。第五阶段应在 ref 之外另存目标间隙前车、后车、事件号及绝对起止帧。按同车对同事件的重叠区间去重。自然汇入、纵向让行、横向避让、时序调整和竞争性机会须分别核查，不能直接从 KYLA 推断。
- action 的 speed 为 m/s，delay 为秒。proxy 为当帧速度代理，plan 为计划，executed 为最终实发。实测代理不会进入实发更新。需要重现旧版实测代理更新时用 [独立回放](../rev41/replay.py)。不能据代理判断控制有无变化。

[本地核验](audit.json) 覆盖 E1 全部 23 段，22 段有查询。2803 个查询中有 2669 个可选择、126 个强制、8 个失效。1031 个查询含目标车并行邻车，12 个查询的车表包含编号 0，5 个查询当帧存在上述切入。目标车六个方向的非负单车引用均能在车表找到，原始前后车与 4.0 投影编号本批一致。每段每个已出现状态取首例做结构校验，共 46 例。逐车资料只保存在受忽略的 work/s42/snapshots.jsonl。

## 三、配对调用与时序

从仓库根目录运行以下合成示例。实际调用时用当前帧构建 snapshot。每个实验实例持有一个 PairedSession，重新开始场景时 reset。可在同一时帧比较多个候选，不允许把多个候选都当成实发动作闭窗。

```python
import sys
sys.path.insert(0, "stage4/handoff42")
from adapter import PairedSession
from example import demo, PLAN, KEEP, records

session = PairedSession()
s = demo(0)
before = session.posterior_snapshot(s)
batch = session.forecast(s, [PLAN, KEEP])
candidate = batch["candidates"][0]
branches = candidate["arms"]["M2"]["branches"]
assert session.posterior_snapshot(s) == before
assert candidate["ramp"]["allow_execution"] is False

# 仅用合成记录模拟窗口结束，计划被改为 KEEP。
actual, observed = records(batch, mode="Y", sent=KEEP)
log = session.close(batch, PLAN["code"], actual, observed)
assert log["reason"] == "updated"
after = session.posterior_snapshot(demo(25))
assert after["M2"]["n_updates"] == 1
```

1. forecast 的同一批次使用相同快照、候选列表和权重。返回的是独立副本。receipt 用于检测内容变动和连接日志，保留原件，另存续策。M0 无偏好，M1 始终等权，M2 唯一可更新。beliefs 包含逐车先验、后验、置信度、熵、角度均值和中位数、更新次数、末次处理的窗末帧、连续计数和识别状态。识别需同一档连续三个有效窗达到 0.8，空值表示未识别。不得补成驾驶员真值。
2. 每个候选的 pre_action 固定，分支按 KYLA 排列。当前假设是观测能无误区分模式，概率是给定可判别条件的模型预测。M2 的分支概率为各档似然按当前后验加权，posterior_after 是假设看到该模式后的分布，kl_nats 为相对原后验的 KL 散度。information_nats 是其概率加权值。M0 无后验，M1 冻结，均不从更新取得信息。零概率分支无假设后验。无法判别、被迫或有竞争干扰的实际观测不能据此强行更新。next_policy_ref 留空，续策按 receipt、候选编号、观测值另表挂接。
3. target_response_paths 的点为相对秒、前向米、左向米、速度、车道占用，原点为主路目标车初始质心，坐标沿初速方向。覆盖 0.2 至 1 秒，L 仅覆盖左移初段。ramp 的状态为 unchecked，feasible 为 null。第五阶段要区分未检查、超时和确无可行解，补齐路径及退出复核后另行决策。
4. close 只接收仿真中同一 ref 的最终实发记录及观测。两者 end 必须是起点加 25 帧，观测 code 与实发动作一致，available_frame 不早于窗末。发生改写时按最终动作重算。重复、重叠、过期、错车、缺执行和无支持等均不更新。迟到观测不能用于比其到达更早的查询。调用者须按仿真时钟在观测真正到达后调用。跨场景重置，实际控制层仍须单独校验来源和指令。

## 四、分清排序变化与控制收益

[合成算例](example.py) 和 [逐步结果](checks.json) 复算任务书中只允许 K/Y 的两间隙示例。A–B 的机会概率为 0.15 + 0.70p，B–C 为 0.60，切换点为 9/14。取 p 为 0.30、0.55、0.75 时，A–B 分别为 0.360、0.535、0.675。两次相邻比较有一次改变排序、零次改变预设首步。加入其他可行模式后，weighted 要求逐项提供条件机会概率。

另选一组合成输入专门检查跨越切换点。固定相对状态，连续输入三个 Y 后，M2 对下一次 Y 的预测从 0.5465 升到 0.6572，A–B 的机会概率升至 0.6100。M1 仍先查 B–C。两组预设首步相同。这个例子只验证计算关系，未做连续动力学仿真，不能估计发生频率或实际收益。

[配对统计](comparison.py) 的 compare 逐事件接收按帧递增的 M1/M2 记录。ranking 为车对排序，plan、executed 应填统一单位的实际动作内容，lateral 为横移记录，outcome 为越高越好的同口径结果。用稳定事件编号连接同一起点，按首次观测到的分歧记录帧数，缺记录、截止前相同、完整随访相同分别统计。summarize 保留全部事件、有效结果分母及负值。真实控制比较数为 0，通行收益未知。固定主路轨迹只改变匝道到达时间的收益要单列。

## 五、复核与复跑

沿用 [4.0 环境](../README.md)，结构校验使用 jsonschema 4.26.0。生成示例和测试无需原始轨迹。E1 核验需本地授权数据及已提取的 work/s4/E1.jsonl。输入校验与 [4.1 拟合记录](../rev41/fit.json) 一致。数据来源为 Moers 等 [The exiD Dataset](https://doi.org/10.1109/IV51971.2022.9827305)，IEEE IV 2022。

```powershell
python stage4/handoff42/example.py
python -m unittest discover -s stage4/handoff42
python -m unittest discover -s stage4/rev41
python -m unittest discover -s stage4
python -m unittest discover -s stage4/prep
python stage4/handoff42/check_e1.py
```

2026-12-18 由 Codex 复核。4.2 新增 13 项、原版 33 项测试全部通过，含两版冻结清单校验。第五阶段算法、闭环与独立配对验收尚未完成。
