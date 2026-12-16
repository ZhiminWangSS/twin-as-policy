# 信息港 360° 工作台与一楼诊断

使用完整 Git 历史、Node.js 22 或更高版本和安装了 numpy、scipy、Pillow 的 Python 3。请在仓库根目录执行以下命令。构建只更新 workbench 内的副本，保留原控制台和机载服务。

```sh
cd TwinBridge
npm ci
npm run setup
cd workbench
sh prepare.sh python3
(cd harbor360 && python3 install.py activate)
python3 -m http.server 8000 --bind 127.0.0.1 --directory site
```

打开 [统一控制台](http://127.0.0.1:8000/interactive.html)。构建自动运行资源、坐标和路线检查。Shadow 页面位于本目录的 TwinBridge/web 副本，未自动接入 8765 后端。浏览器回归脚本另需 Playwright 和 Chromium，可用 CHROME_PATH 指定浏览器。详见 [地图说明](harbor360/README.md)。

## 一楼大厅离线复核

在 field-check 目录放入每段静止采样的 NAME-cloud.ndjson、NAME-begin.json 和 NAME-end.json。每行点云为时间戳与毫米 XYZ 扁平数组组成的二元数组，首尾文件的 odom 包含 stamp、x、y、z（米）和 yaw（弧度）。以下以 hall 为例。

```sh
cd field-check
node decode.mjs ../harbor360/stage
python3 verify.py hall
# 可选，进行全局搜索后重新比较
python3 search.py hall
python3 verify.py hall
```

墙面、旋梯半径和筛选范围针对一楼大厅样本。候选位置间距仅用于检查一致性，不能作为真值误差或导航锚点。report.py、views.cjs 和 ui.cjs 是原现场复盘模板，含固定的示例数值和机位，依赖未随代码发布的照片及采样。更换数据需同步更新模板。
