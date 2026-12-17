# coding-recon-lidar-rgb

基于 **360° 全景视频 + 实测 LiDAR 点云地图** 的极简编码重建版本库（Zero-Harness 单一 Prompt 范式）。

## 版本索引

- **`v1/`** ⭐ 当前推荐基线：极简 360° 全景 + LiDAR 点云单 Prompt + 启动脚本（支持从零一步重建，或基于已有 `build.py` / `maps/` 做厘米级尺度校准；已实测在 3F 99 万点 LiDAR 上达到 `1.83 cm` 3D 中位误差、`76.2%` 在 5 cm 内）。

## 快速使用

在 GPU 服务器（`yxgn-a100-2` 或 `gnode7`）上准备包含 `walkthrough_360.mp4` 与 `lidar/map.ply` 的工作目录，然后运行：

```bash
./v1/run.sh <workdir> "<scene_scope>"
```

示例：

```bash
./v1/run.sh /data0/wangzhimin/work_3f "3F 公司室内与走廊电梯厅"
```

> **算力原则**：Blender Cycles 渲染一律在 GPU 服务器（`yxgn-a100-2` A100 CUDA 或 `gnode7` 4090）执行，不在本地笔记本跑重度渲染。
