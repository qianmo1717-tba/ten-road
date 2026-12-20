# 相关研究对照与创新性审查

本表为定向核查，非穷尽检索。仅列核实过的研究内容，不将“尚未查到”写成“首次”。补全文献对照时，应把论文方法复现与本文当前代理控制器明确区分。

|近邻工作|已有覆盖|本项目必须回答的增量问题|强对照或补证|
|---|---|---|---|
|Schwarting 等，2019，[Social behavior for autonomous vehicles](https://pmc.ncbi.nlm.nih.gov/articles/PMC6911195/)，PNAS|将 SVO 估计、动态博弈预测与自动驾驶控制联系起来，含高速合流和真人轨迹|预测改善之后，安全可行动作会否真的发生变化？|相同车辆、信息、候选与执行器，固定先验对在线后验，按决策时刻给出可改变首选的条件|
|Knaup 等，[Active Learning with Dual Model Predictive Path-Integral Control for Interaction-Aware Autonomous Highway On-ramp Merging](https://arxiv.org/abs/2310.07840)，预印本|主动学习其他驾驶人的模型参数，贝叶斯推断和交互规划用于匝道合流|主动接近是为了调整自身位置、获得信息，还是改变对方行为？|独立关闭环境响应和信息更新，并测量只为识别而采取动作的机会代价。当前主动策略没有显式优化信息收益|
|Zhang、Han、Grammatico，2025，[Automated Lane Merging via Game Theory and Branch Model Predictive Control](https://pure.tudelft.nl/ws/portalfiles/portal/248791975/Automated_Lane_Merging_via_Game_Theory_and_Branch_Model_Predictive_Control.pdf)，IEEE TCST|在不确定交互策略下进行博弈与分支轨迹规划|竞争车辆占用目标间隙时，可行性判断能否比同预算的分支规划更可靠？|移植分支规划基准并统一车辆权限、动作范围、用时和失败规则。7.2 的等权组是内部消融|
|Chen、van Arem、Wang，2022，[Hierarchical Optimal Maneuver Planning and Trajectory Control at On-Ramps With Multiple Mainstream Lanes](https://doi.org/10.1109/TITS.2022.3167727)，IEEE T-ITS|多主路车道下的分层机动规划与轨迹控制|哪些邻车竞争效应在多车道和部分控制权限下仍然存在？|固定主路每车道需求、车种和权限，改变邻道可达性、车道数与切入时机。单独展示双向十车道不足以证明贡献|

## 投稿前需补的文献证据

按高速合流、驾驶偏好后验、主动探测、信息价值、反事实响应、共同动作与多车道分支控制交叉检索，对最相近方法回查原文、补充材料、开源实现和后续引用。记录输入可见性、执行权限、环境是否复用预测模型、样本独立性及失败分母。凡已有同类判据者，比较假设、计算代价、误判代价和适用边界，不能只换场景名。
