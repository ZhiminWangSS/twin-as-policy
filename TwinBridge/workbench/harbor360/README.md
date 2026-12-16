# 清华信息港 360° 本地工作台

本机的[园区总览](http://127.0.0.1:8000/interactive.html?scene=harbor_360_v1)、[三楼平面与剖视](http://127.0.0.1:8000/interactive.html?scene=harbor_360_v1&view=3f)、[统一页只读监测](http://127.0.0.1:8000/interactive.html?bridge=twinbridge)和 [TwinBridge Shadow](http://127.0.0.1:8765/?source=live&view=labv2) 使用同一份新几何。在统一页的左上角可选择原版。默认不加载演示路线。选择目标后生成模拟路线，预设或导出文件均不代表真机实测。

## 版本与坐标

- [上游场景 8862940](https://github.com/ZhiminWangSS/twin-as-policy/tree/8862940577ffdcf3721affafaaa0d3f04574693a/scenes/harbor_360_v1) 提供 GLB、园区正射、通行图、路网和机位资料。[控制台 13d8c9d](https://github.com/ZhiminWangSS/twin-as-policy/commit/13d8c9db4598119587e2e276dae7b7f7e51ad3e1) 增加切换器、8 个机位和电梯动画。此目录保存本地适配。上游的原始场景资产未改写。
- 两个本地站点分别从 site/scenes/harbor_360_v1 和 TwinBridge/web/harbor_360_v1 加载。每次加载都检查模型、两套规划图和底图的 SHA-256，详见 stage/hashes.js。
- 坐标是 ENU 米，原点对应 GCJ-02 经度 113.9471、纬度 22.553。园区栅格为 706 × 706，每格 1 米。三楼由当前显示的 GLB 解码，依据 site_plan.py 的坐标关系投影为 520 × 1220 网格，每格 5 厘米，规划缓冲半径 45 厘米，地面 U 为 9.42 米。分辨率不代表实地精度。
- 三楼和园区的点选规划使用各自栅格。楼梯、电梯等跨层部分来自场景路网，仅做预览。整条路线的网格检查结果保存在导出文件的 traversability_verified 字段。

## 验证及边界

验证包含 253 个节点的坐标往返、12 条路线、楼板边缘与井道拒选、房间预设刚体变换、页面点选导出、离线模拟、机位与场景切换。见 [三楼点选截图](interactive-3f.jpg)。第二个 8766 预览连接在已有预览会话时会返回 403。原会话应保留。

上游清单标明楼层高度、房间尺度含估计值。只读桥接把相对里程计映射到新版房间预设，不能据此确定机器狗在实际工位的位置或绝对航向。8766 执行器和旧标定仍独立使用旧图。本次未修改机载服务、远端 TAP 或下发动作。

## 本地维护

在本目录运行 node verify.mjs 可复核数据。build.sh 接收已克隆仓库目录及含 NumPy、SciPy 和 Pillow 的 Python 解释器路径，重新构建测试页。构建脚本使用已固定的两个 Git 版本。install.py 的 activate 参数切换正式页面，rollback 参数恢复 previous 内的三个页面备份。此过程不重启服务。
