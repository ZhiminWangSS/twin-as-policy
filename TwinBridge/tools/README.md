# 现场工具

这些工具按用途独立运行。它们不属于 npm 安装流程。读取真机的脚本需要本地环境变量 `GO2_SSH` 或相应机载 ROS 环境。

| 目录 | 内容 |
| --- | --- |
| [LabTwin](LabTwin) | 早期局部坐标系工作台。主目录执行过 `npm run setup` 后，运行 `python3 tools/LabTwin/server.py`，打开 [局部合成回放](http://127.0.0.1:8795/#replay)。 |
| [calibration](calibration) | 人工遥控标定回合的里程计、转角、杆臂和模拟回放分析。以该目录为当前目录，输入放入 work 下，包括 fast_lio_calib.json、lab.jsonl 或 round2.jsonl。分析窗口对应原实验，其他回合请调整静止时段。 |
| [campus-merge](campus-merge) | Blender 内的旧版实验室与园区合并、验证和多机位渲染。build.py 在 Blender 参数分隔符后接 TwinBridge 根目录与私有实验室源文件路径，写入 work/campusmerge。脚本限定旧版园区摘要。 |
| [fastlio](fastlio) | 只读时序与 IMU 诊断、两版配置、发布开关差异、可选源码补丁及越界回归用例。verify.py 可在本机验证配置差异。修改发布开关只影响历史地图和路径发布，不保证消除漂移。补丁不自动应用。 |
| [front-cloud](front-cloud) | 前方低回波对照。read.py 在机载 ROS 环境采样，raw.py 和 angles.py 在本机读取 raw.json，history.py 比较本地采集编号。分析需要私有配准包。 |
| [orbvi](orbvi) | macOS USB 枚举与只读热插拔跟踪。orbvi-recover.py 会在故障条件满足时尝试 USB 复位，属于会改变设备状态的独立维护操作。 |

现场原始数据和设备配置文件留在部署环境。请将新采集、模型缓存和本机私有参数保存在被忽略的目录内。
