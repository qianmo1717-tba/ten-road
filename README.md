# 十车道高速公路合流研究

## 7.6 · 十车道第三阶段实验入口

[完整技术方案（在线阅读）](stage7/rev76/stage3/proposal/README.md) · [Word 版](stage7/rev76/stage3/proposal/ten-road-7.6.docx) · [交互式技术图解（下载后用浏览器打开）](stage7/rev76/stage3/proposal/ten-road-7.6.html)

[新窗口交接与复核步骤](stage7/rev76/START_STAGE3.md) · [第一阶段](stage7/rev76/reports/第一阶段_最终验收与第二阶段放行报告.md) · [第二阶段收尾](stage7/rev76/v22/tables/report.md) · [第三阶段配对表](stage7/rev76/v22/tables/stage3_grid.csv)

[第三阶段最新进度](stage7/rev76/stage3/STATUS.md) · [M4 技术方案增补｜入口、第三车道与出口的协同决策](stage7/rev76/stage3/coordination/README.md)

第一阶段保留 P3 与 P3.Link1，第二阶段完成 340＋280＋180 次开发主运行。第三阶段已执行 156 次固定 C2 压力试验，原审核尚未通过。新增协同方案处于设计阶段，INFO 与 LAYER 的 210 个运行号及正式独立验证仍关闭。

## 第七阶段 · 7.3 至 7.5 技术验证

[7.3 信息与动作](stage7/rev73/README.md) · [7.4 竞争与安全](stage7/rev74/README.md) · [7.5 准入审核及技术优先级](stage7/rev75/README.md) · [复核与复跑](stage7/rev75/reproduce.md)

完成开发实验和准入审核，独立确认保持关闭。外部轨迹上的四分类预测有改善，在线个体更新尚未产生额外汇入。优先修正入口安全与静止横移，继续验证竞争窗口。第八阶段正式写作暂停。

## 第七阶段 · 7.2 核心机制专项研究

[7.2 研究报告](stage7/rev72/README.md) · [技术路线调整](stage7/rev72/roadmap.md) · [复算方法](stage7/rev72/reproduce.md) · [第八阶段前置资料](stage8/prep/README.md)

新增 1,024 个局部开发初态中，主动接近相对被动多完成 197 次，固定目标车运动回放后仍多完成 193 次。在线更新与冻结先验均完成 429 次。正式系统安全和独立联合验收尚未通过，暂缓论文主体定稿。

## 第七阶段 · 完整实验体系与开发验收

[7.1 针对性优化报告](stage7/rev71/README.md) · [实现核验和复算](stage7/rev71/reproduce.md) · [同条件配对](stage7/rev71/results/pairs.csv) · [确认状态](stage7/rev71/results/gate.json)

7.1 保留为开发候选。六组同条件比较中，含匝道来源车辆的动态净距不足减少 63 段，静止横移减少 15 段，最小风险处置增加 6 个周期。在线与冻结偏好组的路网请求和轨迹一致。7.0 基线继续保留。

[7.0 研究报告](stage7/README.md) · [实验登记](stage7/protocol.md) · [对照和复算](stage7/reproduce.md) · [逐种子差值](stage7/results/pairs.csv) · [延长清空](stage7/results/clear_pairs.csv)

局部主动接近比被动多完成 47/256 次，冻结偏好更新未改变动作。持续到车开发扫描仍有安全违规，未启动独立联合确认。

## 第六阶段 · 轨迹规划与闭环控制

[6.2 同权限开发对照与风险复核](stage6/rev62/README.md) · [第七阶段实验准备表](stage6/rev62/handoff.md) · [配对差值](stage6/rev62/results/pairs.csv) · [反例回放](stage6/rev62/results/minimum_risk.json)

6.2 保留四种部分权限配置。关闭次车预调速的交互组仍有 16 次原范围动态净距不足、7 个最小风险处置周期。41,984 条预约记录完成对账。正式联合验收未通过安全前置检查。

[6.1 针对性优化与交接](stage6/rev61/README.md) · [局部配对](stage6/rev61/results/paired.csv) · [双向十车道持续到车](stage6/rev61/results/network.csv) · [异常车辆](stage6/rev61/results/static.csv)

6.1 在原 91 个场景中保留 53 辆过线，最小风险处置由 14 个降至 13 个。SUMO 六组开发对照仍有 22 次动态净距不足、2 辆静止横移。正式性能验收暂停。下列 6.0 文件原样封存。

[6.0 局部闭环与验收报告](stage6/README.md) · [控制模型与权限](stage6/model.md) · [逐车台账](stage6/results/vehicles.csv) · [失败快照](stage6/results/failures.json)

91 个场景完成两轮复跑，14 个场景进入最小风险处置。保留未通过结论，仅供局部回归与第七阶段实验设计。

## 第五阶段 · 主动交互与动态汇入机会决策

[5.2 第六阶段离线交接](stage5/rev52/README.md) · [参考接口](stage5/rev52/sample.json) · [独立确认记录](stage5/rev52/confirm.json)

6 个历史背景重叠反例通过局部回归。另取 256 个场景，96 个横移提议中 20 个仍缺少部分进度的撤回方案。只供离线联调，保留 5.1 和 5.0。

### 5.1 针对性优化

[5.1 针对性优化与验收](stage5/rev51/README.md) · [新样本配对表](stage5/rev51/pairs.csv) · [安全反例和复算](stage5/rev51/followup.json)

5.1 在 2,048 个新合成事件中通过末端调速多完成 41 次汇入。在线更新仅改变 1 组控制，未提高完成率。6 个背景交通重叠反例仍需复验。

### 5.0 基线

[5.0 机制、结果与验收](stage5/README.md) · [配对记录](stage5/pairs.csv) · [第六阶段联调样例](stage5/examples.json)

独立合成组中，在线更新改变了 721 / 1,024 组预测，实际控制均与冻结组相同。可开展局部接口联调，稳定收益未通过验收，完整路网闭环待验证。

## 第四阶段 · 多模式行为响应预测与 SVO 在线识别

[4.2 第五阶段接入说明](stage4/handoff42/README.md) · [4.1 短时识别与让行修正](stage4/rev41/README.md) · [4.0 原始评估](stage4/README.md)

4.2 沿用 4.1 参数，补齐实际车辆快照、条件响应分支和配对接口。4.1 改善了纵向让行运动判别，短时间内可靠识别个体偏好的证据仍不足。第五阶段需另验匝道退出路径、闭环执行和通行收益。E2、E3 均已使用。

[数据交接与使用边界](stage4/data_handoff.md) · [数据索引](stage4/data_index.csv) · [下载与验收清单](stage4/十车道_公开轨迹数据下载清单.md) · [第三阶段接口](stage3/handoff.md)

exiD v2.0（E1 地点 3、6；E2 地点 2、5）、INTERACTION `DR_CHN_Merging_ZS` 与 NGSIM US-101 已统一放入本地 `dataset/`（受 Git 忽略），逐文件证据为 `dataset/manifest.csv` 和 `dataset/download_report.md`。4.1 另从本地压缩包提取地点 4 作为 E3。

## 第三阶段 · SVO 调研与驾驶员异质性建模

[提交清单与运行说明](stage3/README.md) · [研究报告](stage3/Stage3.pdf) · [可编辑版](stage3/Stage3.docx) · [补充调查题本](stage3/3B/pilot.html) · [第四阶段接口](stage3/handoff.md)

已按原始题本核对 1,226 份伦理选择问卷，完成合流题本设计与合成参数恢复。现有数据不能支持个人驾驶偏好识别。真人预测试、正式回收及实际行为验证分别待做。

## 第二阶段 · V5.3

[试验报告与复跑步骤](results/v53/README.md) · [分组结果](results/v53/summary.csv) · [配对区间](results/v53/intervals.csv) · [待复核车辆](results/v53/review.csv)

沿用 V5.1 的车道与横移核验方法，以 V5.2 的 space 为参照，仅将匝道人驾货车的决策更新间隔由 0.6 s 改为 0.2 s。20 个新种子、三档需求各组共 5,760 辆匝道车，长滞留从 113 辆降至 15 辆，静止跨线从 94 辆降至 8 辆。剩余两类事件均出现在 5,400 辆/h 压力档，横移可行性仍待验收。这里的数字来自新种子，不与旧种子总量直接配对。

## 三个历史版本

| 版本 | 用途 | 入口 |
|---|---|---|
| [V5](https://github.com/qianmo1717-tba/ten-road/tree/v5-baseline) | 原始模型与历史核验 | [模型说明](V5/baseline/README.md) |
| [V5.1](https://github.com/qianmo1717-tba/ten-road/tree/v5.1-pairs) | 实际车道、候选筛查与配对复跑 | [对照报告](results/pairs/README.md) |
| [V5.2](https://github.com/qianmo1717-tba/ten-road/tree/v5.2-trials) | 末端滞留与静止横移敏感性试验 | [试验报告](results/trials/README.md) |

main 展示最新成果。各版本分支保留独立快照。使用 V5.1 接口时请区分事后风险筛查与在线观测。V5.2 中表现较好的 space 组将长滞留从 113 辆降至 94 辆，静止跨线从 104 辆降至 79 辆，分档配对区间均包含零，尚未通过横移验收。

## V5.1 配对对照

[结论、字段字典与复跑步骤](results/pairs/README.md) · [分组结果](results/pairs/summary.csv) · [候选车对](results/pairs/candidates.csv)

复用 V5 的 60 次原始运行，补跑无匝道和下游限速各 60 次。实际车道已按发车与逐帧记录核验。压力档关闭匝道后，主线 D 断面流量平均增加 159 辆/h。下游强限速组存在未完成行程。

以双向十车道、单向五车道的公开数据参数化场景开展 SUMO 背景仿真。结果限于模型假设，未做现场标定。

## V5 基线与核验

- [基线说明](V5/baseline/README.md) · [模型与复跑](V5/baseline/) · [完整成果包](V5/baseline.zip)
- [核验记录](V5/audit/验收记录.csv) · [风险计数](V5/audit/交互分组计数.csv) · [核验报告、证据与程序](V5/audit.zip)
- [公开副本校验值](V5/SHA256.txt) 。压缩包解压至各自目录，已移除本机绝对路径并更新内部清单。历史核验中引用的哈希对应原归档。未包含原始 FCD、个人问卷与第三方文献。原核验的跨批次程序还依赖本地历史试验。

V5 共 60 次背景运行。5,760 辆匝道车中，113 辆在加速车道末 30 m 首次占用 L1 前连续低速至少 10 s，104 辆在跨界期间纵向静止，75 辆同时满足两项。不得仅以仿真清空认定横移可执行。需求表 lane 仅为抽样值。
