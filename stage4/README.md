# 第四阶段　数据准备与交接

**2026-12-17 · 数据准备完成，尚未开始建模**

[数据交接](data_handoff.md) · [数据索引](data_index.csv) · [原始下载与验收清单](十车道_公开轨迹数据下载清单.md) · [第三阶段接口](../stage3/handoff.md)

四套公开轨迹数据已统一放入本地私有目录 `data_private/stage4/`，并从本仓库根目录的 `dataset/` 目录联接访问。`dataset/` 被 Git 忽略，原始数据不上传。

| 编号 | 角色 | 数据 | 状态 |
|---|---|---|---|
| E1 | P0 主数据 / 主开发 | exiD v2.0，地点 3、6，23 条录制 | OK |
| E2 | P1 独立验证 | exiD v2.0，地点 2、5，19 条录制 | OK |
| I1 | P1 中国场景验证 | INTERACTION `DR_CHN_Merging_ZS`，11 个文件 | OK |
| N1 | P2 五车道补充 | NGSIM US-101，三个时段 TXT | OK；CSV 截断仅作转换版 |

- 逐文件清单：`dataset/manifest.csv`（250 个文件，247 OK / 3 PARTIAL）。
- 完整验收报告：`dataset/download_report.md`。
- Codex 开始前先读 [`data_handoff.md`](data_handoff.md)：地点编号、录制键、车型标签、单位、字段哨兵值、E1/E2 隔离和许可证边界都在里面。
- 本阶段没有训练模型、裁剪事件、平滑或重采样；后续研究任务由用户另行下发。
