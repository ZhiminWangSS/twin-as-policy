# Twin as Policy — 真机实时部署交接文档（yxgn-go2 · 清华信息港）

> **致小鹏（XPengLin / `pp52474894`）**：本文档整理了 **Twin as Policy** 项目的全部实时部署上下文、已完成高德地理校准与三轮 Review 的清华信息港数字孪生资产，以及与 `yxgn-go2` 现有服务的精确对接方案，供你（以及机载 Codex）直接上手联调真机。

- **项目主页（含概念图与双频架构图）**：https://zhiminwangss.github.io/twin-as-policy/
- **GitHub 仓库**：https://github.com/ZhiminWangSS/twin-as-policy （已邀请 `pp52474894` 为 Collaborator）
- **狗上交接目录**：`/home/unitree/twin_as_policy_handoff/`（已同步本文件 + `campus_manifest.json` + `.glb` + 核心渲染图）

---

## 1. 系统核心架构（双频闭环，零场景训练）

我们不再把仿真当离线训练场，而是直接把 **GPT-6.3 Astra** 基于 7 分钟实拍视频 + 高德卫星地图 Coding 重建出的 **Simulated World（数字孪生）** 当作全局策略本身，拆成快/慢双环部署到 `yxgn-go2`：

1. **快环（10–50 Hz · 里程计融合 + 传统规划 + 机载执行）**
   - 实时读取狗上 `go2-mid360s-fastlio.service` 的 `/Odometry`（`O_T_B(t)`，Livox Mid-360S + FAST-LIO，稳定度远高于纯腿式里程计）；
   - 结合最新全局锚点 `W_T_O(t_k)`，计算狗在 Twin ENU 世界坐标系中的实时位姿：
     ```
     W_T_B(t) = W_T_O(t_k) · O_T_B(t)
     ```
   - 在 Twin World（`campus_manifest.json` 的 124 节点 / 130 边导航图 + 障碍物几何）中由传统全局/局部规划器生成相对机身航点，复用现有 `geonav_go2` / `astra-go2` 底层运动接口（CasADi MPC + 官方避障 `--oa on` + `RemoteGate` 遥控急停）执行。
2. **慢环（约 5 s 间隔 / 0.2 Hz · GPT 视觉重定位与仿真世界修正）**
   - 每隔 **~5 秒** 读取 `go2-orbvi-camera.service` 的实时画面（优先 `/dev/shm/orbvi_live/pano.jpg` 360° 全景图或 `rectified.jpg` 四向矫正图，可彻底消除走廊/广场视觉混叠）；
   - 通过 5G / Tailscale 发给主机端 **GPT-6.3 Astra**，与 Twin World 渲染视角做视觉重定位对齐；
   - **只更新低频锚点 `W_T_O(t_k)`**（不覆写高频 `/Odometry`，避免控制跳变），同时按需在线修正 Simulated World 局部几何差异。

---

## 2. 已就绪的数字孪生资产（v2.0 · 高德地理校准 + 3 轮 Review）

| 文件 | 说明 |
| :--- | :--- |
| `blender_tsinghua_harbor/campus_manifest.json` | **导航核心数据（v2.0）**：12 栋楼宇、124 个校准航点、130 条拓扑边、117.26 m 规划主路线、地标坐标与高德校准参数 |
| `blender_tsinghua_harbor/tsinghua_info_harbor.glb` | 1:1 真实尺度 3D 孪生网格（用于轻量化可视化 / 碰撞检查 / 视角渲染） |
| `blender_tsinghua_harbor/tsinghua_info_harbor.blend` | Blender 5.3.1 完整工程文件（可随时切任意相机视角渲染供 GPT 对比） |
| `blender_tsinghua_harbor/reconstruct_tsinghua_harbor.py` | 全自动 Coding 重建与渲染脚本（含 `harbor_shading.py` / `harbor_gltf.py`） |
| `blender_tsinghua_harbor/calibration_comparison.png` | 高德卫星图 vs 孪生正射图 & 实拍原视频 vs Blender 渲染校准对比图 |
| `assets/realtime_deploy_arch.png` | 双频实时部署系统框架图 |

### 坐标系契约（关键！）
- **Twin World `{W}`**：右手 ENU 坐标系，单位 **米（m）**，**+X = 东（East），+Y = 北（North），+Z = 上（Up）**，`z = 0` 为广场地面。
- **高德地理锚点（GCJ-02）**：`center = (22.5530°N, 113.9471°E)`，`z=18` 分辨率 `0.5515 m/px`，原点像素 `(u0=702.99, v0=541.77)`，转换公式：
  - `E = (u - u0) * 0.5515`，`N = (v0 - v) * 0.5515`
- **glTF 轴向注意**：`.glb` 导出遵循 glTF Y-up 标准，轴映射为 `[east, up, -north]`，在仿真/可视化加载时请注意与 ENU 转换。

---

## 3. `yxgn-go2` 现有可直接复用的机载服务（已实测在线）

经检查，`yxgn-go2`（Tailscale IP `100.64.43.56`，局域网 `192.168.100.92`，用户 `unitree`）当前两项 `systemd` 服务均已在运行：

| 机载服务 / 目录 | 状态 | 复用方式 |
| :--- | :--- | :--- |
| `go2-mid360s-fastlio.service` | **active (running)** | 订阅 ROS 2 `/Odometry` 作为快环 `O_T_B(t)`（比纯腿式里程计更稳）；可选用 `/cloud_registered` 做局部近距避障校验 |
| `go2-orbvi-camera.service` | **active (running)** | 直接读取 `/dev/shm/orbvi_live/pano.jpg`（全景）或 `rectified.jpg`（四向针孔），每 ~5 s 回传主机供 GPT 重定位；网页监控 `:8090` |
| `/home/unitree/geonav_go2/` | 已部署 | 复用 `robot_service.py`、`orbvi_pano.py`、`fast_lio_calib.json`、`go(u,v,yaw)` FIFO 队列与 Shadow/Live 安全切换 |
| `/home/unitree/astra-go2/` & `/home/unitree/lightnav_ws/` | 已部署 | 复用 `lightnav_bridge.py` 遥控仲裁（`--remote-monitor` 确认 `AUTO`）、CasADi MPC、`--oa on` 官方避障与 3 s 动作租约 |

---

## 4. 需要小鹏协助联调的 4 项具体任务

1. **5G 室外链路与 Tailscale 稳定性验证**
   - 确认 Go2 切到 5G 室外后 `yxgn-go2.taildf2efe.ts.net` (`100.64.43.56`) 与主机/GPU 服务器间的延迟与丢包情况，确保每 5 秒上传一张 JPEG（~150–300 KB）及 10–50 Hz 位姿心跳稳定。
2. **机载桥接接口整理（`TwinBridge` 服务端）**
   - 基于现有 `geonav_go2/robot_service.py` 或 `astra-go2/sdk_bridge.py` 暴露 3 个轻量 HTTP/WebSocket 接口给主机 Twin Planner：
     - `GET /api/odom` → 返回当前 FAST-LIO `/Odometry` `(x, y, z, yaw, stamp)` + `remote_state`
     - `GET /api/pano.jpg`（及 `/api/front.jpg`）→ 直接读取 `/dev/shm/orbvi_live/pano.jpg` / `rectified.jpg`
     - `POST /api/move_to` & `POST /api/stop` → 相对机身 `(dx, dy, dtheta)` 下发至现有 CasADi MPC（保持 `RemoteGate` + `--oa on` 最高优先级）
3. **开机初始重定位 & `W_T_O` 航向对齐校验（Shadow 模式先行）**
   - 先在 **Shadow 只读模式**（不下发运动）下，用遥控器推/走一段科研楼广场，观察 `/Odometry` 经初始 `W_T_O(t_0)` 映射到 Twin World 后的轨迹方向与实际地砖/大门是否 1:1 吻合（确认无 yaw 符号反转或 ENU 轴错位）。
4. **Live 模式短程闭环首测**
   - 确认遥控器 `AUTO` 且人手持急停待命；先测 **15–25 m** 科研楼前广场 → 连廊/花坛路径（验证 5 秒间隔 GPT 重定位修正 `W_T_O` + 传统控制器平滑跟踪），并同步录制三视角素材（第三人称跟拍 + Twin 实时轨迹 + Orbvi 视角）。

---

## 5. 快速检查命令（在 `yxgn-go2` 上执行）

```bash
# 1. 确认雷达里程计与四目相机服务正常
sudo systemctl status go2-mid360s-fastlio.service go2-orbvi-camera.service

# 2. 确认内存盘实时全景图正在刷新
ls -lh /dev/shm/orbvi_live/

# 3. 确认遥控器状态为 AUTO（实机运动前必查）
python3 /home/unitree/lightnav_ws/lightnav_bridge.py --remote-monitor --duration 5

# 4. 查看本交接目录资产
ls -lh /home/unitree/twin_as_policy_handoff/
```
