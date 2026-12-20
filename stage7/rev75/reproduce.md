# 7.3–7.5 复核与复跑

## 只核对公开记录

从仓库根目录执行。实跑环境 Python 3.14.6、NumPy 2.5.1、pandas 3.0.3。运行时保持 Python 断言开启。以下命令不分配正式种子。verify.py 核对分组、等价性、事件计数、同输入、按初态配对抽样及需求预筛。缺少原实现与独立验证时，正式状态固定为关闭。

```powershell
python -B stage7/rev75/verify.py
python -B stage6/test_stage6.py
python -B stage6/rev62/test62.py
python -B stage7/check7.py
python -B stage7/rev71/test71.py
python -B stage7/rev72/test72.py
```

旧测试共 44 项，其中包含 R0009 重建车序、跨步、双占用、撤回、队列交接和正式排除规则。重建用例通过不能替代原始事件全量复现。

## 复跑新实验

在单独的临时工作副本中运行。脚本保护既有输出。需将副本的待生成文件先另存，保留旧版 ZIP、7.3 的 inputs.json 和所有原版证据。仅本机计时、压缩字节和绝对路径相关摘要可能因环境而异，核查解压表内数值。生成文件为 rolling.zip、identity.zip、transfer.json、revisit.zip、tree.zip、channels.csv、windows.zip、boundary.csv、insertion.csv、grid.csv、screen.csv、receipts.csv、decision.json。不要在原成果目录重新初始化。

```powershell
python -B stage7/rev73/rolling.py stage7/rev73/rolling.zip
python -B stage7/rev73/identity.py stage7/rev73/identity.zip
python -B stage7/rev73/rolling.py bench
python -B stage7/rev73/transfer.py dataset/ngsim_us101/extracted
python -B stage7/rev74/branches.py
```

外部检查单独依赖本地 US-101 三段原始 TXT，启动时比对冻结校验值。freeze.py 仅为冻结过程记录，禁止用它替换已登记校验值去适配新数据。实测轨迹、个体数据及第三方文献不随仓库发布。

## SUMO 与本地重放

沿用[6.2 的 SUMO 运行条件](../../stage6/rev62/reproduce.md)，并保留[7.1 联合请求](../rev71/reproduce.md)和[7.2 原生背景](../rev72/reproduce.md)对应的本地 s71net 和 s72native 工作目录。若从头生成，分别将相应脚本输出到 work/s71net 与 work/s72native。历史对照轨迹的逐车辆行摘要须与已发布 ZIP 一致。

```powershell
python -B stage7/rev74/network74.py work/s74net
python -B stage7/rev75/diagnose75.py work/s74net
python -B stage7/rev74/windows.py work
python -B stage7/rev75/screen.py work
python -B stage7/rev74/causes.py work
python -B stage7/rev75/receipts.py work
python -B stage7/rev75/verify.py --init
```

本轮两次写清单受文件占用影响，6,500 档 75403 的 CV71 和 POST71 用同配置在 s74retry 重跑。只读取完成且存在审计摘要的版本。两次重试没有增加独立样本。若全程成功无需重试目录。每个事件在本地 buffers74 下按运行名分组，压缩 JSON 行依次为时刻、研究方向车辆及命令。车辆数组为道路纵向中心、横向中心、速度、车长、车宽、实际车道。索引含起止帧和前后 15 帧。buffer 为解压后逐行 SHA-256。FCD 以逐车辆 XML 行校验，commands 含解除外部控速请求。时间关联严格排除事件开始帧。原 7.1 的仅计算非负速度请求时会遗漏单独横移，本轮按原始请求表复核。

控制台计时独立于科学输出。传感误差、竞争提示概率和首帧速度上界均为开发诊断。切入时机、次车位置和权重属于实现选择，初始登记未逐项指定。未作盲法独立确认。
