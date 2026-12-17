目标：
直接基于当前目录下的 360° 全景实拍视频 `walkthrough_360.mp4`（3840×1920 equirectangular 全景格式），在 Blender 中 100% 还原其中的 **3F（三楼室内全部空间：实验室工位区、设备区、茶水区、入口玄关、三楼走廊与电梯厅）**——重点利用 360° 全景无死角信息，保证空间布局、房间拓扑与相对位置、通道宽度与走向、物体摆放、材质与光影与真实视频完全一致。

已有输入：
- 当前目录下的原始 360° 全景视频：`walkthrough_360.mp4`（你可以用 `ffmpeg` 自行定位其中的三楼室内片段，并按需抽帧或用 `v360=e:flat` 展开前/后/左/右任意朝向的透视画面）。

要求输出（保存在当前目录）：
- `scene.blend`：完整的 3F Blender 工程文件
- `scene.glb`：可直接用于 Web 3D 交互查看的 glTF 二进制模型（Z-up 导出标准 glTF Y-up）
- 若干张 Cycles 渲染图（至少包含：`render_topdown.png` 切顶俯视全貌图、`render_lab.png` 实验室主视角、`render_entry.png` 入口玄关视角、`render_corridor.png` 三楼走廊视角、`render_elevator.png` 电梯厅/中庭视角）

环境：
- 当前工作目录：<workdir>
- 已安装 `ffmpeg`、`ffprobe`、`python3` 和 Blender（无头运行命令：<gpu_blender_cmd>）

你可以自由决定建模方式、360° 视角展开对照和自检迭代轮次，直到你确认渲染图与真实 360° 视频在空间布局和细节上高度还原。
