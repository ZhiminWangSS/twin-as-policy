# 模型、通行图和点云

## 用公开模型复算三层导航图

在 TwinBridge 目录先完成根说明中的安装和 Python 环境配置。以下命令解码和网页相同的 Draco 网格，在工作目录生成三角面，再重建三层导航图。最后一步会核对固定版本的文件摘要。

```sh
mkdir -p work/official
node mapping/import-official.mjs work/official ../blender_tsinghua_harbor ffbf2adc507dac741a60a309b7c8039c73db38d7
.venv/bin/python pilot/build_floor.py work/official
npm test
```

几何导出沿用[场景坐标变换](../scene/geometry.json)。脚本检查园区 ENU、航点和实验室对应关系。栅格从地面支撑面开始，投影离地 3.5 至 97 厘米的障碍。更新场景后需重新检查坐标、楼层、门洞和连通性，成套更新 [official.js](../web/official.js)、安装脚本和导航图的校验值。

## 现场数据流程

1. [survey.mjs](../survey.mjs) 与 [survey-core.mjs](../survey-core.mjs) 关联雷达点和机身位姿。每个采集窗口只使用同一里程计周期的数据。
2. [observations.py](observations.py) 负责采样、整平和坐标变换。[lab.py](lab.py) 管理模型版本。[mesh.py](mesh.py) 导出实测网格。[patches.py](patches.py) 对多窗口新增和多视角射线清除分别进行检查。单一静止视角不能补全遮挡区域。
3. [register.py](register.py) 搜索平面位姿，[relocalize.py](relocalize.py) 与 [fusion.py](fusion.py) 检查实测参考图、模型和留出集。既有实验的部分脚本绑定原始采集编号，复用到新场地前需准备对应数据。
4. 具备私有配准包和两组采集时，执行 `.venv/bin/python mapping/check_official.py work/official`，生成局部的 fit.json 对比直接配准与旧图投影结果。这一步不发布位姿。
5. [export_lab_v2.py](export_lab_v2.py)、[align_lab_v2.py](align_lab_v2.py)、[merge_lab_v2.py](merge_lab_v2.py) 以及 [Blender 合并工具](../tools/campus-merge) 用于历史 V2 流程。它们依赖特定模型层级与源文件摘要。当前公开版直接使用仓库的三层场景，离线演示不需要重新合并或安装 Blender。
