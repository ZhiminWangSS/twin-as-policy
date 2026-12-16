# TwinBridge · Go2 与清华信息港三层数字孪生

浏览器工作台把 Go2 的 FAST-LIO 里程计、雷达观测和前视图接入园区模型。科研楼三层的平面图、三维视图和 Shadow 演练使用同一份场景几何。日常选点、仿真和双服务预览使用[统一控制台](../interactive.html)。这里保留本地定位、点云和独立的操作员工作台。

## 快速启动

[统一页的点云与设备监测、Go2 机载客户端和受监督执行适配器](tap_go2/README.md)可独立使用。默认不发送动作。

克隆完整仓库，使用 Node.js 20 或更高版本。在仓库根目录执行以下命令。

```sh
cd TwinBridge
npm ci
npm run setup
npm run offline
```

打开 [本机控制台](http://127.0.0.1:8765/)。默认从科研楼三层开始播放约 22 秒的**合成轨迹**，无需机器人或 SSH。点击「实验室」查看剖面，用「室内」菜单切换工位、走廊和梯厅。按 Ctrl+C 停止服务。需要支持 WebGL 2 的浏览器来显示三维模型。

安装步骤从锁定的 npm 依赖准备 Three.js、Draco 和 Leaflet，从[统一地图包](../blender_tsinghua_harbor)复制网页模型、正射图、清单和 1 米栅格。三楼 5 厘米栅格通过相对符号链接引用同一份 navigation.json。首次安装依赖后，演示可在本机离线运行。手动选择高德底图会发出网络请求。若后续园区资产变化，安装脚本会尝试读取本地 Git 历史中的 [ffbf2ad](https://github.com/ZhiminWangSS/twin-as-policy/commit/ffbf2adc507dac741a60a309b7c8039c73db38d7)，并核对文件摘要。

## 代码导览

| 路径 | 用途 |
| --- | --- |
| [server.mjs](server.mjs)、[reader.py](reader.py)、[transform.mjs](transform.mjs) | 本地只读服务、里程计订阅、机身中心修正和 ENU 转换 |
| [camera.py](camera.py)、[vision.mjs](vision.mjs) | Go2 前视图采集、特征匹配和关键帧管理 |
| [web](web) | 3D 园区、楼层剖切、平面图、点云与路线显示 |
| [survey.mjs](survey.mjs)、[mapping](mapping) | 同步采集、配准、实测建图、跨窗口增量修正与回滚 |
| [boot](boot) | 机载时钟和里程计健康检查、开机重定位、只读结果同步 |
| [pilot.mjs](pilot.mjs)、[pilot](pilot) | Shadow 规划、动态障碍更新、演练与独立的真机控制模块 |
| [tools](tools) | 早期 LabTwin、标定、Blender 合并、FAST-LIO 与相机诊断 |
| [test](test) | 离线回归、故障注入和需要现场资料的集成测试 |

## 坐标和定位边界

- 统一使用米、弧度和 ENU。东为正 X，北为正 Y，向上为正 Z。航向以东为零，逆时针为正。Three.js 中的坐标为 `(E, U, -N)`。
- 桥接层沿朝向后移 0.295 米，将雷达位置转换成机身中心。配准显示层不重复扣减。里程计周期变化后旧变换失效。
- 现场版用两次独立观测检查几何匹配和实测参考图的一致性。初次验证新版三楼时，直接配准内点率分别为 51.6% 与 53.45%，低于 68% 门槛。现场版沿用 V2 定位参考，按共用 ENU 投影到新版。模型中的工位与障碍位置仍需现场核对。
- 三层导航栅格分辨率 5 厘米，按半径 45 厘米检查净空。Shadow 用八邻域 A* 规划，并叠加近期雷达障碍。若机身投影落在模型净空缓冲带，界面会显示冲突。20 厘米内有合格栅格时，可从单独标出的模拟起点预览。真机标记保持不动，导出文件标有 `simulationOnly`。

## 现场接入

公开目录不包含 SSH 配置、设备地址、真实轨迹、相机帧、原始点云、私有实验室模型或配准包。没有这些资料时，使用上面的离线演示。**部署主机应保留自己的校准和定位资产**。请勿将合成测试数据写入现场目录。

1. 在本机 SSH 配置中设置经核验的 Go2 别名，使用已信任的主机密钥。将环境变量 `GO2_SSH` 设为该别名或 `user@host`。未设置时，主服务默认离线。不要把口令或密钥写入仓库。
2. [机载与定位说明](boot/README.md)列出了参考图和 ROS 依赖。备齐与本机匹配的资料后执行 `npm start`，在 8765 检查里程计周期、定位状态、点云与模型的对应关系。
3. 单独在同目录运行 `node pilot.mjs`，打开 [Shadow 页面](http://127.0.0.1:8766/?mode=shadow)。该页需要有效的实时姿态、雷达与现场参考图，点选终点后才会显示路线。一个标签页独占演练订阅。演练只更新模拟机身，不发送运动指令。

真机执行模块依赖现场已有的 Astra、GeoNav、SDK、遥控接管和急停条件。默认演示和自动化测试都不启动执行器。macOS 的「启动真机导航.command」会启用操作员服务，仅供现场联调。启动服务、安装脚本和 Git 提交均不会自动部署到机器人。

## 验证

```sh
npm test
python3 -m venv .venv
.venv/bin/python -m pip install -r mapping/requirements.txt
.venv/bin/python -B -m unittest discover -s test -p '*_test.py' -v
python3 tools/fastlio/verify.py
```

Node 测试包含回环端口上的 HTTP 和 WebSocket 测试。Python 测试缺少私有采集时会明确跳过两项。配齐原始实验归档后可运行 `npm run test:site` 验证 V2 参考图、原始配准和机载同步。现场测试的采集编号与原实验对应。

[场景重建和配准](mapping/README.md) · [现场部署边界](boot/README.md) · [诊断工具](tools/README.md)
