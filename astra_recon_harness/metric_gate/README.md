# TwinBridge 几何核验与修正

将 RGB 视频重建出的 Blender 场景与同一区域的 LiDAR 扫描对齐，计算偏差，输出可旋转的离线报告。适合逐个房间、逐层检查。在三楼这类场景中，先看配准状态，再看红区。颜色表达局部几何差异，无法区分错位、遮挡、家具移动和建模偏差的全部原因。

## 在 macOS 或 Linux 上试跑

从仓库根目录执行以下命令。示例由脚本生成，无需连接 Go2 或调用模型服务。请将真实点云、配置和输出报告保存在仓库及网页服务目录之外。

需要 Python 3.11+、Node.js 22.12+ 和 C++17 编译器。Mac 上可使用 Xcode Command Line Tools。Linux 可把 `GATE_FONT` 指向中文字体。纯数值核验走 CPU，交互视图使用浏览器 WebGL 2。只有写出 Blender 副本时需要 Blender。

```bash
workspace="$(mktemp -d)"
python3 -m venv "$workspace/venv"
source "$workspace/venv/bin/activate"
gate="$PWD/astra_recon_harness/metric_gate"
cd "$workspace"
python -m pip install -r "$gate/requirements.txt"
python "$gate/example.py" demo
python "$gate/gate.py" --config demo/config.json --out result --correct --strict
python "$gate/test_gate.py"
```

打开 `result/report.html`。合成测试的吊顶高出 27 cm，修正后在独立视点复核。此数据只用于软件测试。输出目录须为空，以免误读旧版通过结果。

## 换成真实扫描

将示例 `demo/config.json` 作为字段参考，替换所有模拟数据和坐标。文件路径相对于 JSON。使用同一里程计时段的多份定点扫描，每个文件对应一次静止采集。只提供拟合数据也能出诊断图。建议至少从房间两侧采集，另外保留一份不同位置的扫描做独立验收。

| 字段 | 含义 |
| --- | --- |
| `model` | 已有 RGB 重建的静态二进制 GLB。支持普通与 Draco 三角网格，导出前烘焙实例、骨骼和形态键。保留对象名称。 |
| `navigation` 或 `enu_from_local` | 前者为匹配原始 GLB 哈希的 TwinBridge navigation.json。后者为从局部坐标到 Blender 东北天坐标的 4×4 刚体矩阵。两者都省略时视为单位阵。 |
| `roi` | 局部米制范围 [xmin, ymin, zmin, xmax, ymax, zmax]。Z 向上，地板面在 Z≈0，X 和 Y 尽量沿墙。每层单独分析。 |
| `training` / `holdout` | 拟合组和独立验证组，都是对象列表。每项提供 `path`、同一里程计 `epoch`、以米表示的雷达原点 `origin_m`。支持 XYZ 的 PLY、PCD、N×3 NPY，LAS/LAZ 需可选依赖。二进制 PLY 需顶点在前且标量属性，PCD 需未压缩。`scale_to_m` 只转换点云文件单位。 |
| `local_from_scan` | 从点云米制坐标到局部坐标的 4×4 刚体矩阵，按行存储，使用列向量。不允许缩放或镜像。省略时须提供 `base_z_m`，先拟合地面，再搜索平面位置和航向。自动结果只是候选。 |
| `check_points` | 独立核对点，每行 [扫描 X,Y,Z, 局部 X,Y,Z]。至少三对分散、平面不共线且未用于拟合的固定地标。默认各点偏差不超过 7.5 cm，平面去中心矩阵第二奇异值须大于 0.4 m。请对照实测地标，不能复制候选变换生成验证点。 |
| `sections` | 例 `[{"axis":"x","at":3.5,"label":"走廊"}]` 表示在 Y=3.5 m 画 X–Z 剖面。`axis=y` 则固定 X。实测点默认取剖面两侧各 10 cm。 |
| `environment` | `indoor` 或 `outdoor`，双向距离和水平误差 P90 上限分别为 0.20 m 或 0.50 m。 |
| `layer_limits_m` | 可额外约束 `floor`、`desk`、`overhead` 的同层绝对高度差 P90。分层为相对本层地面的 −0.18 至 0.24 m、0.53 至 1.28 m、1.91 至 5.5 m。其他高度用剖面或关键尺寸框检查。 |
| `critical` | 指定门框等必须检查的位置。每项提供 `name`、`axis`（0/1/2 表示 X/Y/Z）、`tolerance_m`、一或两个局部 `boxes`。两个框时同时检查净宽，`width_tolerance_m` 默认 0.05 m。每个框须包含目标平面三角形中心和至少 20 个实测点，避免混入其他表面。 |
| `editable` | 可平移的单独静态网格节点名列表，默认空。报告的分对象表中可查看名称。组合网格如同一对象内的地板与吊顶需先在 Blender 拆开。 |

若文件为 TwinBridge 的 `scan.ply` 且同目录有 `session.json`，脚本读取时段、姿态和观测质量，并按现有 29.5 cm 前向偏置估计雷达原点。静止期间原点包围盒对角线需小于 6 cm。运动时合并的点云缺少逐束原点，只作诊断。明显漂移、跨时段及相机到雷达标定问题应先处理。脚本不读取实时传感器。

```bash
python "$gate/gate.py" --config my_lab.json --out inspection
python "$gate/gate.py" --config my_lab.json --out corrected --correct --strict
python "$gate/gate.py" --config my_lab.json --out review --correct --strict \
  --blend source.blend --blender /path/to/Blender
```

## 怎么看报告

- 先看 `alignment.json`。缺少独立检查点、候选有歧义、沿用旧整平参数、射线原点缺失、缺少验证组或两组最近观测原点间距不足时为 `UNVERIFIED`。默认间距 0.5 m，可用 `min_baseline_m` 调整，最低 0.35 m。重复扫描和里程计跨时段直接报错。
- `metrics.json` 记录区域、模型哈希、门限、失败项、耗时和 Python 主进程峰值内存。默认对点云按 5 cm 体素稀疏化。正向为实测点到模型最近三角面的三维距离。反向在模型表面按面积分层采样，取有对应回波方向、满足深度和射线可见条件的点，再找最近实测点。采样默认约 6 cm，可调 `sample_m`。单次最多 45 万个模型表面样本。
- 表面支持率分母含模型在区域内采到的背面、家具内部及遮挡处，不能解释为房间面积覆盖率。缺测区域呈灰色，多视点冲突呈紫色。缺少回波不能证明通道畅通。`min_coverage` 默认 0.25。双向和水平项均至少需 80 个样本，限值按拟合组及验证组分别检查，配置的各高度层至少需 30 对匹配点。
- `xy.png` 显示中间高度非水平面点的水平误差，数字为每米格 P90。`height.png` 显示地面、桌面候选、上方水平面的同层高度差中位数。模型减实测为正时模型偏高，负值表示偏低。`sections.png` 为竖直剖面。`coverage.png` 为观测支持投影。`cells.json` 给出每米格统计和水平有符号分量。
- `lidar_skeleton.json` 含墙段、桌面、地面和上方主要水平面。射线穿过的开口也可能是玻璃，不能自动认作门。`residuals.npz` 保存实测 p、最近点 q、差值 q−p、距离 d、对象 ids、同层高度差 dz、分层 bands、反向样本 a 及可见性 vis 等。`error_heatmap_3d.glb` 是局部检查区域的细分顶点色网格，可放回原 ENU 场景查看。
- `--correct` 依据拟合组中位偏移生成白名单对象的单轴平移候选。要求至少 60 点、投影支持率 ≥25%、主轴绝对中位差 ≤3.5 cm、修正量 2.5–35 cm、该轴厚度 ≤40 cm、移动前后完整包围盒都在区域内。门洞重建、移除障碍、整栋缩放、移动整组楼板等不适用。
- 通过拟合组检查后，沿用固定配准在独立组做修正前后比较。`patch.json` 保存提案及决定，`holdout_comparison.json` 记录前后误差。若两个方向的距离、分层、关键部位或覆盖表现超出退化容差，拒绝候选。`FAIL` 表示有可用配准但未达验收条件。`--strict` 在 `FAIL` 或 `UNVERIFIED` 时返回 2。
- 仅 `PASS` 时，核验目录才写入 `freeze.json` 和 `scene_web.glb`。传入 `--blend` 时，对通过复测的修正额外检查 Blender 对象名、约束及世界包围盒，保存 `review.blend` 副本。原件保持不动。通过只对指定区域和可观测数据有效。发布之前仍须复核模型、重建导航网格和另做真机验证。

## 接入视频重建

原有 `astra_recon_harness/run_recon.py` 增加了 `--metric-config my_lab.json --metric-refine-rounds 1`，保留原来的 `--video` 等参数。可先用 `--dry-run` 查看提示词。需要原流程的 FFmpeg、Blender 和已配置的 Codex。建议在新的工作目录中运行，基准模型存放在该目录之外。

1. 迭代时预先锁定独立核过的 `local_from_scan`。拟合阶段只打开 `training` 文件，生成四幅图和带数量、符号、坐标的 JSON，交给原有 RGB 几何轮。`--training-only` 可单独生成这套资料。
2. 拟合组超限时最多追加指定的 0–3 轮几何修订，默认 0。观测覆盖不足或多视角冲突时停止。RGB 模型修改遵循提示词和原有流水线，白名单硬约束仅适用于独立脚本的确定性平移。
3. 在所选的最后一个几何、材质或导出阶段做严格复核。若包含导出，直接复核最终 `scene_web.glb`。验收报告放在工作区同级目录，失败时流程非零退出。原重建工作目录可能已有中间模型，只有验收目录的 `freeze.json` 表示该区域过关。
4. 默认的独立核验、合成测试、本机启动器不会调用远程 GPT。显式启用原 RGB 流程时沿用原模型服务。另可在 `--correct` 下选用 `--codex-model MODEL` 对平移提案按编号筛选，只向该步骤提供候选摘要。模型服务可能产生费用。源码包不含真实点云、视频或密钥。
