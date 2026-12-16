# Go2 机载定位与本机同步

这些脚本面向原有 Go2 环境。安装 Node 依赖不会注册系统服务，也不会重启 FAST-LIO。读数接口与真机控制模块相互独立。

## 机载依赖

- ROS 2 Foxy、CycloneDDS、Livox MID-360S 驱动、FAST-LIO、Unitree SDK 和 NumPy、SciPy。原机载目录以 `/home/unitree` 为基础，参考 [supervisor.py](supervisor.py)、[reader.py](../reader.py) 和 [camera.py](../camera.py) 的导入与路径。
- 机载服务环境中的 `GO2_HOST_IP` 和 `GO2_LIDAR_IP` 分别对应雷达网口主机地址和雷达地址。脚本按原环境检查 eth0。启动前核对实际网口、MID360s_config.json、设备配置以及 `geonav_go2/fast_lio_calib.json` 的整平矩阵。
- [guard.py](guard.py) 检查时钟跳变、传感器新鲜度、静止初始化和异常位姿。[supervisor.py](supervisor.py) 管理机载子进程，具备恢复能力，不能当作普通只读诊断脚本直接试跑。
- [onboard.py](onboard.py) 使用两组独立的静止观测和双参考图。每组需通过地面、同步、几何和交叉检查。两组解作用于同一机身位姿时，平移差应小于 15 厘米，航向差小于 3°。定位失败时保留未定位状态。

## 本地私有资料

| 目录 | 需要的资料 |
| --- | --- |
| `web/fusion/` | 原 V2 合并场景 campus.glb、match.json 和报告引用的扫描快照 |
| `web/measured/r003/`、`web/lab-v2/` | 实测参考网格与报告、实验室模型和 alignment.json |
| `mapping/fusion/`、`mapping/history/` | 匹配的 geometry.json、floor.npz、版本与观测索引 |
| `pilot/lab.json` | 由原 V2 模型生成的真机预检障碍图 |
| `surveys/`、`mapping/archive/`、`mapping/runs/` | 现场采集、留出集与离线验证数据 |

[build.py](build.py) 从已核对的本地模型构建机载参考包，可在 TwinBridge 目录执行 `python3 boot/build.py work/boot`。该步骤仅生成本地文件。[preflight.py](preflight.py) 需要在具备上述 ROS 环境的机载端运行。部署前请核对原有服务和备份路径，避免同时启动两套驱动。参考包的安装与系统服务切换需要在现场独立完成。

本机 [sync.mjs](sync.mjs) 只通过 [read_result.py](read_result.py) 获取结果。它检查里程计周期、扫描时间戳、几何摘要、内点率与多组一致性，再保存到本机。新安装需要先放入已有的有效参考包。不要用空报告或占位文件冒充定位成功。
