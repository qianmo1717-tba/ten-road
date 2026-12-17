# 第四阶段数据交接（Codex）

**2026-12-17 · 数据准备完成 · 未开展第四阶段建模**

本文件只交接数据入口、字段和泄漏边界。第四阶段研究问题仍以用户后续任务为准；接口和模型假设见 [`stage3/handoff.md`](../stage3/handoff.md)。原始数据不在 Git 中。

## 1　数据位置

- 从仓库根目录访问：`dataset/`
- `dataset/` 是指向本地 `data_private/stage4/` 的目录联接，已写入本地 `.git/info/exclude`，不要提交、不要上传。
- 四个数据集已经并列：`dataset/exid/`、`dataset/interaction/`、`dataset/ngsim_us101/`。
- 逐文件证据：`dataset/manifest.csv`（250 行；247 个 OK，3 个 PARTIAL，均为 NGSIM 截断 CSV）。
- 完整核验说明：`dataset/download_report.md`。
- 本页下方 [`data_index.csv`](data_index.csv) 是简化入口表。

## 2　数据角色与分组边界

| 编号 | 角色 | 数据与地点 | 录制/文件 | 行数 | 状态 |
|---|---|---|---:|---:|---|
| E1 | P0 主数据，主开发集 | exiD v2.0，地点 3、6（Bergheim Römer、Merzenich Rather） | 23 条 | 5,783,535 | OK |
| E2 | P1 独立验证，不混入 E1 | exiD v2.0，地点 2、5（Aachen Brand、Aachen Laurensberg） | 19 条 | 6,327,165 | OK |
| I1 | P1 中国场景外部验证 | INTERACTION DR v1.1，`DR_CHN_Merging_ZS` | 11 个连续文件 | 2,554,331 | OK |
| N1 | P2 五车道补充 | NGSIM US-101 南向，2005-06-15 | 3 个时段 TXT | 4,098,933 | OK；CSV 为 PARTIAL |

**泄漏边界：** 在用户给出新的研究方案前，先按原清单的角色执行。E1 用于开发/训练或调参，E2、I1、N1 只作独立验证或补充；不要把 E2 合并回 E1 开发集，不要因为“数据都是轨迹”而跨数据集随机拆分或拼接。现阶段没有新的冻结录制划分；若第四阶段需要折或留出，必须在代码与报告中冻结并说明，不能使用第三阶段的问卷留出替代车辆/轨迹留出。

## 3　exiD 入口

- 轨迹、两类元数据、底图：`dataset/exid/extracted/data/{recordingId:02d}_{tracks,tracksMeta,recordingMeta}.csv`、`{recordingId:02d}_background.png`。
- `locationId` 必须读 `dataset/exid/extracted/data/{recordingId:02d}_recordingMeta.csv`，不是文件名前缀。索引：
  - `dataset/exid/docs/exid_e1e2_site_summary.csv`
  - `dataset/exid/docs/exid_e1e2_recording_verification.csv`
  - `dataset/exid/docs/exid_all_recordings_index.csv`
  - `dataset/exid/docs/exid_field_availability.csv`
- E1 实际 `recordingId`：地点 3 为 53—60（8 条），地点 6 为 78—92（15 条）。
- E2 实际 `recordingId`：地点 2 为 39—52（14 条），地点 5 为 73—77（5 条）。
- 帧率 25 Hz；每段连续。`tracks` 主键为 `(recordingId, trackId, frame)`；`trackId` 是段内编号，不能只按 `trackId` 跨段连接。E1/E2 合计 32,180 个 `(recordingId, trackId)`。
- 坐标是本地 UTM-like 坐标系（SI 单位）；`xCenter/yCenter` 是车辆质心位置，加上 `recordingMeta` 的 `xUtmOrigin/yUtmOrigin` 得 UTM 坐标；`heading` 单位为度，速度 m/s，加速度 m/s²。各地点使用自己的局部坐标系，不能跨地点直接拼接位置。
- 车型字段是 `tracksMeta.class`：全集 `car 22,021 / truck 8,732 / van 1,427`，无 VRU、bus、motorcycle。不要把 `car` 细分为客车，也不要由轨迹反推“人驾/自动”身份。
- 已直接提供的字段包括：`laneletId`、`latLaneCenterOffset`、`laneWidth`、`laneChange`、`leadId/rearId`、左右邻车 ID、`leadDHW/leadDV/leadTHW/leadTTC`。车辆同时位于多个 lanelet 时，部分 lane 字段是分号分隔的列表（例如 `laneletId`），读入时须按字符串处理；`leftAlongsideId`/`rightAlongsideId` 大量为空表示没有同侧并行邻车；`-1`、`-1000` 等是哨兵值，不能当测量值。
- **限速字段异常：** 42 段的 `recordingMeta.speedLimit` 全部为 `-0.2778`；未拿它当有效限速。若模型需要限速约束，先向数据方确认或从地图另行核验。
- 地图同时有 Lanelet2 与 OpenDRIVE：`dataset/exid/extracted/maps/lanelet2/{locationId}_{name}.osm`，`dataset/exid/extracted/maps/opendrive/{name}/{name}.xodr`。四地均可解析；每个 `tracks` 行有 `laneletId`，`laneChange` 等字段可用。
- E1/E2 合计 187 个 exiD 文件（含 1 个原始 ZIP）。原始 ZIP 还含地点 0、1、4，但未提取，也不属于 E1/E2。

## 4　其他数据集入口与陷阱

### I1 · INTERACTION

`dataset/interaction/extracted/recorded_trackfiles/DR_CHN_Merging_ZS/vehicle_tracks_{000..010}.csv`；

- 11 个连续文件，合计 2,554,331 行；`track_id` 在每个文件内重新编号，键至少含文件/录制；100 ms；
- 字段：`track_id, frame_id, timestamp_ms, agent_type, x, y, vx, vy, psi_rad, length, width`；
- 全部 `agent_type=car`，没有独立 truck 标签；没有车道 ID、横向偏移、换道标记、邻车 ID、TTC、THW；需要时后续结合地图和轨迹计算；
- 地图：`dataset/interaction/extracted/maps/DR_CHN_Merging_ZS.osm`（另有 `.osm_xy`），50 个 lanelet；
- 状态 OK。

### N1 · NGSIM US-101

`dataset/ngsim_us101/extracted/vehicle-trajectory-data/{0750am-0805am,0805am-0820am,0820am-0835am}/trajectories-*.txt`；

- **必须用 TXT**：三个原始 TXT 合计 4,098,933 行，10 Hz（100 ms）；CSV 每文件恰好 1,048,575 行，是截断的官方转换版；
- 18 字段，含 `Vehicle_ID, Frame_ID, Global_Time, Local_X/Y, Global_X/Y, v_Length/Width, v_Class, v_Vel, v_Acc, Lane_ID, Preceding, Following, Space_Headway, Time_Headway`；
- `v_Class`：1=motorcycle，2=auto，3=truck；`Lane_ID` 1—5 最左至最右主线，6 为辅助车道，7 为入口，8 为出口；
- 英制：长度/位置/车头间距 ft，速度 ft/s，加速度 ft/s²，车头时距 s；`Global_Time` 是 UTC epoch ms，当地时段为 PDT；不可与公制轨迹直接拼接；
- 官方站点包 TXT 行数 4,098,933；门户 `Location=us-101` 计数 4,802,933，差异未解决（详见下载报告）；不要把门户计数当作本包行数，也不要混用两套来源；
- 车道/字段/时段说明和 CAD/GIS/正射图在 `dataset/ngsim_us101/{docs,extracted/...}`；
- 状态 OK；三份 CSV 标为 PARTIAL（仅作转换版，不用于完整分析）。

## 5　第四阶段开始前必须保留的边界

1. 先读 [`stage3/handoff.md`](../stage3/handoff.md) 与 [`stage4/十车道_公开轨迹数据下载清单.md`](十车道_公开轨迹数据下载清单.md)；接口是 4A 候选概率接口，不是执行控制器。
2. 现有问卷没有与这些轨迹或受访者相连；不得把问卷记录分派给车辆，不得把问卷特征当作个人驾驶 θ；不得把 AV 策略参数当作人的 θ。
3. 公开轨迹不能直接提供个体 SVO 真值或可靠的人驾/自动驾驶身份；第四阶段若估计，只能作为潜在/概率情形，并保留无 SVO 基线。
4. 在线可用输入只限该时刻已观测或由当前状态预测的信息；事后风险筛查、事件后标注、未来信息不能回流为预测特征。
5. 同一车辆/目标车/随机种子/问卷受访者分组单元不能拆分到训练与留出；观测窗重叠、目标交换和失败样本单独记录。
6. 不修改 `raw/`、`extracted/` 原始数据；派生结果放 `stage4/` 的公开可追踪目录或本地被忽略目录。原始轨迹、问卷、完整 FCD 不上传 GitHub。
7. 许可证：exiD v2.0 为非商业学术使用，不得分发原始或修改版；INTERACTION 数据 CC-BY-4.0；NGSIM 按官方访问/使用条款；需引用对应数据集。
8. 本准备阶段只核验和索引数据，没有做模型训练、特征工程、事件裁剪、平滑或重采样。

## 6　最短复核命令

```powershell
# 只读查看总入口与字段可用性
Get-ChildItem dataset
Import-Csv dataset/exid/docs/exid_e1e2_site_summary.csv
Import-Csv dataset/exid/docs/exid_field_availability.csv
```

```python
import pandas as pd
base = "dataset/exid/extracted/data"
# 先查 locationId 再取对应录制，不能从 recordingId 直接推地点
meta = pd.read_csv(f"{base}/53_recordingMeta.csv")
tracks = pd.read_csv(f"{base}/53_tracks.csv", low_memory=False)
print(meta[["recordingId", "locationId", "frameRate", "duration"]])
print(tracks.columns.tolist())
```

数据核验和索引已完成；下一步按用户给定的第四阶段任务开始，不要重做下载或重新申请 exiD。
