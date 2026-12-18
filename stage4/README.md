# 第四阶段 · 多模式行为响应预测与 SVO 在线识别

版本 4.0，2026-12-18。[Word 报告](Stage4.docx) · [PDF 报告](Stage4.pdf) · [评估预案与标签手册](protocol.md) · [完整指标](results/holdout.json) · [仿真](results/synthetic.json) · [第五阶段调用样例](results/requests.json) · [文件校验](SHA256.txt)

**建议保留 M0 和 M1，M2 只并行记录。** 独立地点的概率预测小幅改善，尚不能把主车预测为 Y 当作允许汇入的证据。未运行控制收益试验。V5 原型、V5.1 配对数据和 V5.2 试验保持独立。

## 留出结果

exiD v2.0 的地点 3、6 开发，地点 2、5 整段留出。19 段共 7,066 个查询，目标 1,230 辆，无法判别 1,340 个，失效 21 个，两组重叠 7 个。完整分类分母 5,712，轨迹分母 7,037。真实偏好、驾驶自动化身份、实际计划指令和主动让行动机均未知。M2 在这里用独立实例回放速度代理。

| 指标 | M0 无偏好 | M1 冻结先验 | M2 逐车更新 |
|---|---:|---:|---:|
| NLL | 0.097459 | 0.096745 | 0.095682 |
| Brier | 0.041376 | 0.041520 | 0.041131 |
| ECE | 0.006502 | 0.008048 | 0.008151 |
| 准确率 | 97.51% | 97.50% | 97.50% |
| 召回 K / 5493 | 5487 | 5486 | 5487 |
| 召回 Y / 77 | 2 | 2 | 2 |
| 召回 L / 74 | 58 | 58 | 57 |
| 召回 A / 68 | 23 | 23 | 23 |
| 非 Y 中误报 / 5635 | 2 | 4 | 3 |
| 预测 Y 中误报 | 2/4 | 4/6 | 3/5 |
| 首选 ADE / FDE，米 | 0.10176 / 0.22909 | 0.10154 / 0.22865 | 0.10155 / 0.22868 |
| 最优 ADE / FDE，米 | 0.09526 / 0.21422 | 同左 | 同左 |
| 实测 θ 误差、覆盖与识别时间 | 不适用 | 无真值 | 无真值 |

![置信度与实际命中率](results/calibration.png)

M2−M1 的 ΔNLL 为 −0.001063，按录制重抽的 95% 区间 [−0.001663, −0.000318]。12 段改善，7 段恶化。地点 2、5 分别为 −0.000253、−0.001669。货车 −0.000484，其他车 −0.002178。尚无后验的 1,171 窗与 M1 相同，已有更新的 4,541 窗为 −0.001338。逐段、混淆矩阵、失效、误判、样例与区间见完整指标。[事后分解](results/diagnosis.json) 显示 Y、A 改善，L 恶化。局限包括类别不均衡、标签规则与特征共用当前运动量、前视区域有限、发布轨迹自身可能经过离线处理。相邻窗口虽不重叠，仍有相关性。E2 已经使用，后续若按结果改模型应另留未使用数据。

同模型抽样诊断用 300 个独立种子、9,000 次选择。M0、M1、M2 的 NLL 为 0.74807、0.73210、0.66611。M2 的角度 MAE 3.32°，95% 可信区间覆盖 100%，255/300 识别，成功者中位 15 秒。M1 均值误差 20°，先验区间覆盖 100%，无识别。M0 无 θ。实测每车中位仅 6 个查询，不能移用上述识别率。仿真是离散选择机制自检，未模拟交通流。

## 第五阶段接口

从仓库根目录执行。示例只使用合成状态，调用实发接口时须附上同车同窗的观测记录及实际后续轨迹。

```python
import json, sys
from pathlib import Path
sys.path.insert(0, "stage4")
from interface import Online
demo = json.loads(Path("stage4/results/requests.json").read_text())[0]
s = demo["state"]
actions = [x["u"] for x in demo["candidates"]]
online = Online()
key = ("demo", 64001, "B")
forecasts = online.forecast(key, s, actions)
stamp = dict(key=key, start=0, end=25)
sent = dict(**stamp, final=True, action=actions[1])
seen = dict(**stamp, code=actions[1]["code"], mode="Y", usable=True,
            source="synthetic", future=forecasts[1]["paths"]["Y"]["points"])
audit = online.close(key, 0, s, actions[0], sent, seen)
assert audit["audit"]["reason"] == "updated"
```

- 主车状态用 SI 单位。v、a 为速度和加速度，kind 取 car、truck、van。已知自动驾驶车传 automatic=True 会拒绝，改调其既定策略。front、back、lf、lb 为本车道和左邻道前后净距，df、db、dlf、dlb 为对应邻车速度减主车速度，lead_a 为前车加速度。dx 为匝道车领先质心距，half 为两车长度和的一半。lateral、vy、width、lane 是向左偏移、横速、车宽和实际车道，room 为邻道初筛，cut 和 throttle 分别表示已知冲突和限流。入口要求主车占据外侧车道，外部需另查禁行、扫掠、横移和下游空间。
- u 包含唯一编号 code、速度 speed、延迟秒 delay。模型保留第三阶段的自他代价结构。共享 E1 多项回归得分 xW，L2 系数 1。M0 仅使用 xW。各 θ 的得分另减 3×(cosθ·Ci+sinθ·CE)，在掩码内做 softmax。Ci=(0,0.28,0.45,−0.18)，CE=(0,−0.85,−1,0.6) 乘接近强度。该强度为 exp(−|一秒预测后净距|/25−delay/2)，均为情景假设。θ 取 0°、30°、60°，不从个人问卷赋值。
- probabilities 三行依次 M0、M1、M2，列顺序 KYLA。likelihood 行按 θ 递增。paths 保存可用模式的概率和五步轨迹，含车道占用。预测期只覆盖左移初段，未执行碰撞验证。failure 禁止使用，转入等待或保守跟驰。forced 不更新。
- 在线状态按场景、独立种子、主车 ID 保存，25 Hz 整数帧。每次先保存候选预测，等实发窗口闭合后再调用 close。后验正比于旧权重乘实发动作的观测似然。更新不接受候选替代、时间错配或动作编号不一致。重复、交叠、受限、无信息、零似然保留原分布。换车取独立记录，场景重启时 reset。连续控制出现窗内多次改写且无法对齐时，传 usable=False。无实发时严格接口不更新。
- 实测私有日志 work/s4/log.jsonl 包含场景录制、时帧、目标与匝道、初态、代理、前后身份、切入事件、预测、观测、先验和后验。cuts 顺序为帧、切入车、变化前前后车、变化后前后车。实测 seed、plan、executed 为空。work/s4/simulation.jsonl 是合成诊断日志。失败及中途离场均保留。不得发布私有日志。

## 复跑与记录

Python 3.14.6、NumPy 2.5.1、pandas 3.0.3、SciPy 1.18.0、Pillow 12.3.0。只调用接口需要 NumPy。绘图默认用微软雅黑，可给 chart.chart 传入字体文件路径。按[数据交接](data_handoff.md)放置自己获准使用的数据，先核查 dataset 与 work 在 Git 忽略范围内。复跑会刷新同名输出，建议使用干净工作副本。

```powershell
python -m unittest discover -s stage4/prep
python -m unittest discover -s stage4
python stage4/extract.py E1
python stage4/train.py
python stage4/extract.py E2
python stage4/evaluate.py
python stage4/diagnose.py
python stage4/chart.py
```

[输入校验](results/inputs.json)按 SPLIT 录制顺序，对 recordingMeta、tracksMeta、tracks 的 SHA-256 和文件名列表再取 SHA-256。Windows 换行。发布包校验按仓库根目录计算。前期记录见[数据准备快照](prep_20261217.md)和[准备复核](prep_review.md)。

| 复核日期 | 版本及证据 | 复核人 | 结论与遗留 |
|---|---|---|---|
| 2026-12-18 | [读取准备](prep/) | Codex | 通过。补测 14 项，录制 53、78 两张表与试跑一致。沿用末帧缺失警告 |
| 2026-12-18 | [4A、4B 4.0](model.py) | Codex | 已提交。屏蔽、归一化和候选轨迹可复算，Y 召回偏低 |
| 2026-12-18 | [4C 4.0](test_model.py) | Codex | 通过。11 项模型和接口测试通过，需另测闭环接口 |
| 2026-12-18 | [4D 4.0](results/) | Codex | 证据不足。无真实 θ 和数值验收线，保留负结果及简单基线 |

数据引用见 Moers 等，[The exiD Dataset](https://doi.org/10.1109/IV51971.2022.9827305)，IEEE IV 2022，958–964。原始数据、派生轨迹、问卷及论文不随仓库发布。
