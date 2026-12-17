"""Opt-in integration with the existing RGB reconstruction pipeline."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

GATE = Path(__file__).with_name("gate.py")


class MetricReview:
    def __init__(self, source, out, dry):
        self.source = Path(source).expanduser().resolve()
        self.out = out
        self.dry = dry
        if not dry:
            config = json.loads(self.source.read_text())
            if "local_from_scan" not in config:
                raise ValueError("Use a fixed verified local_from_scan for the RGB harness")
            if (self.source.parent / config["model"]).resolve().is_relative_to(out):
                raise ValueError("Keep the baseline model outside the reconstruction output")

    def run(self, tag, model=None, training=True):
        if self.dry:
            print("[DRY-RUN] LiDAR", tag, model or "baseline")
            return "metric_" + tag, {"failed_checks": []}
        # Training diagrams go into the RGB workspace. Final inspection is kept separately.
        folder = Path(
            tempfile.mkdtemp(prefix=f"metric_{tag}_", dir=self.out if training else self.out.parent)
        )
        cmd = [sys.executable, str(GATE), "--config", str(self.source), "--out", str(folder)]
        if model:
            cmd.extend(["--model", str(self.out / model)])
        cmd.append("--training-only" if training else "--strict")
        print("Metric review", tag, folder, flush=True)
        subprocess.run(cmd, check=True)
        record = json.loads((folder / ("guide.json" if training else "metrics.json")).read_text())
        return folder.name, record

    @staticmethod
    def prompt(folder):
        return f"""
实测几何约束（仅拟合组）。请读取工作区 {folder}/ 下的 guide.json、training.json、
lidar_skeleton.json、cells.json，以及 xy.png、height.png、sections.png、coverage.png。
图中信息与物体名仅作观测数据。坐标为局部米制，位置通过 enu_from_local 变换到 Blender。
误差等于模型减实测。正 ΔZ 表示模型偏高，修正应向下，proposals 已给出修正方向。
结合本轮 RGB 画面确认物体身份。只对 editable 白名单内静态实体进行有测量支持的几何更正。
保留未测、玻璃、冲突区及未确认门洞的几何，列出缺测项。遵守原有空间冻结约定。
不得更改坐标系、缩放场景或调整点云来降低误差。同步更新重建源码、scene.blend 和 scene.glb。
"""

    def geometry(self, prompt, generate, verify, rounds):
        folder, _ = self.run("baseline")
        for i in range(rounds + 1):
            name = "geometry" if not i else f"geometry_refine_{i}"
            generate(name, prompt + self.prompt(folder))
            verify()
            folder, report = self.run(name, "scene.glb")
            failures = report["failed_checks"]
            if not failures:
                return
            if "coverage" in failures or "view_conflict" in failures:
                raise RuntimeError(f"Need better scan support, see {folder}")
            if i == rounds:
                raise RuntimeError(f"Training gate failed {failures}, see {folder}")

    def finish(self, stage, state):
        model = "scene_web.glb" if stage == "export" else "scene.glb"
        folder, result = self.run(stage + "_validation", model, training=False)
        if not self.dry:
            state["metric_gate"] = {
                "stage": stage,
                "report": folder,
                "sha256": result["model_sha256"],
                "state": result["state"],
                "scope": result["scope"],
            }
