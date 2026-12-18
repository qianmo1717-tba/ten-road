# 第四阶段准备：E1 按帧读取与地图核验

工作副本：`codex_ten-road`（`main`，提交 `6efa61f`）。只读 E1（地点 3、6；录制 53—60、78—92）及两张地图；未打开 E2、INTERACTION、NGSIM 的轨迹，未改动数据、历史文件、Git 配置或目录联接，未提交或推送。

## 文件与依赖

- `exid_reader.py`：E1-only 读取、车型多对一连接、分号字段解析、按帧访问。
- `check_e1.py`：复用上述读取函数，生成两张私有核验表。
- `test_prep.py`：只用临时合成数据；不访问真实 exiD。
- 本说明。依赖：Python 3.14.6、pandas 3.0.3、numpy 2.5.1（其余为标准库）。

## 函数调用

```python
import sys
sys.path.insert(0, "stage4/prep")
from exid_reader import load_recording, get_frame

rec = load_recording("dataset", 53)       # data_root 也可指向 data_private/stage4
rec.recording_meta                         # recordingMeta 的单行 dict（原值）
rec.tracks_meta                            # 原始 tracksMeta DataFrame
rec.tracks                                 # 原始 tracks + class + 解析/标记列
rec.frame_rate, rec.location_id, rec.recording_id, rec.speed_limit_valid

hit = get_frame(rec, 0)                    # 已读录制缓存；不重读 CSV
hit.frame_exists, hit.tracks               # DataFrame 只有该原始帧的行
miss = get_frame(rec, 4)                   # 例：声明末帧比实测多 1 时无帧
miss.frame_exists                          # False；miss.tracks 为空且列/dtype 同 rec.tracks
```

`load_recording` 先按 E1 编号拦截，再读 `recordingMeta.locationId` 复核；非 E1 抛 `PermissionError`，且不构造或打开路径。主键 `(recordingId, trackId, frame)`、车型连接、行数、缺失车型、重复键有冲突均抛 `ValueError`，不去重。`trackId` 是录制内编号；跨录制同号不合并。`get_frame` 只做原帧精确筛选，不查前后帧、不补行、不插值、不重采样。相对时间由帧差 / `frame_rate` 计算（本数据首帧为 0）；帧率 25 Hz，米、秒、航向角度制、车辆质心坐标（本地 UTM-like 坐标，加 `recordingMeta.xUtmOrigin/yUtmOrigin` 得 UTM）。

## 返回列和异常标记

原始 39 列保持原顺序和原值；`class` 来自 tracksMeta（car/truck/van），随后追加：

- `laneletId_parsed`、`latLaneCenterOffset_parsed`、`laneWidth_parsed`、`lonLaneletPos_parsed`、`laneletLength_parsed`：按 `;` 拆分后的 tuple；空为 `()`，语法不合法为 `None`。原始文本列不变。
- `leftAlongsideId_parsed`、`rightAlongsideId_parsed`：并行车 ID tuple，空为 `()`；`0` 是有效 ID，不当作缺失。其他邻车 ID/指标不改写、不取绝对值、不填零；说明书的无车/无测量哨兵包括 `-1`（多项 ID/DHW/THW/TTC）与 `-1000`（leadDV），空并行列表单独表示无并行车辆。
- `laneFieldsAligned` / `laneFieldsIssue`：四个偏移/宽度/位置/长度列表必须与 laneletId 等长且可解析。不等长或异常单独标 False 并写明字段及数量，保留原解析 tuple，不退回首项。
- `speedLimit` 原值保留在 `recording_meta`；E1 全为 `-0.2778`，`rec.speed_limit_valid` 为 False，禁止当有效限速使用。`check_e1` 的同名列也标 False。

## 复跑与输出

```powershell
python -m unittest discover -s stage4/prep -p "test_*.py"
python stage4/prep/check_e1.py --data-root dataset --recordings 53 78 --out "<私有>/pilot"
python stage4/prep/check_e1.py --data-root dataset --all-e1 --out "<私有>/full"
```

`<私有>` 在仓库外；本次为 `../data_private/stage4/prep_runs/pilot` 与 `.../full`。每次运行只写 `e1_checks.csv`、`lanelet_lookup.csv`；逐段处理完即释放轨迹表，不写轨迹副本。`e1_checks` 每录制一行，含计数、重复键/未匹配车型、末帧异常和原因；`lanelet_lookup` 每 `(locationId,laneletId)` 一行，含左右边界 way ID、共享边界候选、出现录制数、`matchStatus`（`map_observed`、`map_only`、`observed_unknown`、`map_incomplete`）。`sharedBoundaryLinks` 用 `;` 分隔三元组 `其他lanelet:本lanelet侧别:其他lanelet侧别`；共享只表示几何边界候选，不代表同向、合法换道或存在可用间隙。

## 实际结果

- 合成测试：**11/11 通过**（覆盖跨录制同号、ID 0、分号多车道、空并行、错位对齐、末帧少一帧、重复主键、缺车型、缺失帧、非 E1 拒绝、地图未知编号/一对多/无匹配、地图专用 lanelet 保留）。
- 全量（只跑一次）：**23 段，5,783,535 行，16,352 辆**；car 10,279、truck 5,176、van 897。地点 3：8 段、2,568,085 行、6,932 辆（4,179/2,269/484）；地点 6：15 段、3,215,450 行、9,420 辆（6,100/2,907/413）。与给定清单一致。
- 重复键 0、未匹配车型 0；lanelet 行为单值 5,654,813、多值 128,722、空 0、未解析 0，合计等于 5,783,535；未知编号行 0，lane 字段对齐异常 0。
- 23 段均 **PASS_WITH_WARNINGS**（无 FAIL）。唯一警告是每段最大 trackId 有 1 辆：tracksMeta 的 `finalFrame` 和 `numFrames` 均比实测大 1（共 23 辆，全部是 actual = declared−1；首帧异常 0，末帧晚于声明 0）。这些车辆保留，不补帧；完整轨迹末帧信息只在私有核验表，不能作当前帧预测输入。逐段 trackId、声明/实测值在 `tracksMetaMismatchDetails`。
- 地图：108 个 lanelet（地点 3 为 65、地点 6 为 43；边界解析完整）。88 个 `map_observed`、20 个 `map_only`、未知编号 0、地图缺边界 0；共享边界候选数 0/1/2 的 lanelet 分别 5/58/45 个。地图中没有车辆的 20 个 lanelet 保留在 lookup。

未解决/注意：上述末帧差是上游元数据差异，本次只记录，不修数据；`speedLimit=-0.2778` 标记无效但不改原值；本次没有做事件筛选、车道变化解释、阈值、数据划分、模型、SVO 估计或 SUMO。后续使用 NGSIM 时注意：**2,847 是不同 Vehicle_ID 数，三个时段共 6,101 条分段轨迹；后续用“时段 + Vehicle_ID”联合标识，不能写成独立自然人数量。**
