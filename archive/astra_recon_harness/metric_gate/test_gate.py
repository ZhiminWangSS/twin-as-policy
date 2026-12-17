"""Run locally with python astra_recon_harness/metric_gate/test_gate.py."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

from bvh import query
from data import dump, model, read, rigid, sha, xyz
from example import fixture
from gate import checks, config, run, training_guide
from heat import B, G, R, U, Y, colors
from hook import MetricReview
from measure import anchors, validate_inputs, visible
from repair import options


class Geometry(unittest.TestCase):
    def test_triangle_and_occlusion(self):
        triangles = np.array([[[0, 0, z], [2, 0, z], [0, 2, z]] for z in (1, 2)], float)
        p = np.array([[0.3, 0.3, 1.8], [2.2, 0, 1.0]])
        q, k = query(triangles, p)
        np.testing.assert_allclose(q, [[0.3, 0.3, 2], [2, 0, 1]])
        self.assertEqual(list(k), [1, 0])
        o = np.array([0.3, 0.3, 0])
        q, k = query(triangles, p[:1], o)
        np.testing.assert_allclose(q, [[0.3, 0.3, 1.0]])
        hit, _ = visible(
            triangles, np.array([[0.3, 0.3, 1.0], [0.3, 0.3, 2.0]]), [(np.array([[0.3, 0.3, 2.0]]), o)]
        )
        self.assertEqual(hit.tolist(), [True, False])

    def test_thresholds_and_sign(self):
        np.testing.assert_equal(colors(np.array([0.099, 0.1, 0.2, 0.201, np.nan])), [G, Y, Y, R, U])
        np.testing.assert_equal(colors(np.array([-0.051, -0.05, 0, 0.05, 0.051]), True), [B, G, G, G, R])
        m = {k: {"n": 101, "p90": 0.33} for k in ("forward", "reverse", "xy")}
        m.update(coverage=0.50, conflicts=0, critical=[])
        self.assertEqual(len(checks({}, m)), 3)
        self.assertEqual(checks({"environment": "outdoor"}, m), [])

    def test_insufficient_controls(self):
        cfg = {"check_points": [[i, 0, 1, i, 0, 1] for i in range(5)]}
        self.assertFalse(anchors(cfg, np.eye(4))["verified"])
        cfg["check_points"].append([0, 2, 0, 0, 2, 0.15])
        self.assertFalse(anchors(cfg, np.eye(4))["verified"])
        with self.assertRaises(ValueError):
            rigid(np.diag([1, -1, 1, 1]))
        with self.assertRaises(ValueError):
            rigid(np.diag([1, 1, 1.01, 1]))

    def test_scans(self):
        a = {"epoch": "x", "sha": "a", "origin": [0, 0, 0]}
        with self.assertRaisesRegex(ValueError, "duplicate"):
            validate_inputs([a], [a])
        with self.assertRaisesRegex(ValueError, "epochs"):
            validate_inputs([a], [dict(a, epoch="y", sha="b")])
        self.assertEqual(validate_inputs([a], [dict(a, sha="b")]), 0)

    def test_pc_reader(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "test.pcd"
            v = np.arange(300, dtype="<f4").reshape(-1, 3)
            f.write_bytes(
                b"FIELDS x y z\nSIZE 4 4 4\nTYPE F F F\nPOINTS 100\nDATA binary\n" + v.tobytes()
            )
            np.testing.assert_equal(xyz(f), v)
            f = f.with_suffix(".ply")
            np.savetxt(
                f,
                v,
                header="ply\nformat ascii 1.0\nelement vertex 100\nproperty float x\nproperty float y\nproperty float z\nend_header",
                comments="",
            )
            np.testing.assert_equal(xyz(f), v)

    def test_reject_oversized_object(self):
        row = {
            "id": 0,
            "name": "ceiling",
            "bounds_local_m": [0, 0, 0, 4, 4, 3],
            "median_delta_m": [0, 0, 0.25],
            "projected_coverage": 1,
            "support": 200,
            "mad_m": [0, 0, 0],
        }
        cfg = {"roi": [0, 0, 0, 4, 4, 3], "editable": ["ceiling"]}
        self.assertEqual(options(cfg, {"objects": [row]}), [])
        row["bounds_local_m"] = [0, 0, 3, 5, 4, 3]
        self.assertEqual(options(cfg, {"objects": [row]}), [])
        row["bounds_local_m"] = [0, 0, 3, 4, 4, 3]
        self.assertEqual(options(cfg, {"objects": [row]})[0]["shift_m"], [0, 0, -0.25])


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.d = Path(self.temp.name)
        fixture(self.d)
        self.file = self.d / "config.json"
        self.cfg = config(self.file)

    def test_guide_does_not_open_holdout(self):
        self.cfg["holdout"][0]["path"] = "nonexistent"
        report = training_guide(self.cfg, self.d / "guide")
        self.assertIn("forward_p90", report["failed_checks"])
        self.assertAlmostEqual(report["proposals"][0]["shift_m"][2], -0.27, places=3)
        self.assertFalse((self.d / "guide/freeze.json").exists())

    def test_strict_mode_no_baseline(self):
        bad = read(self.file)
        bad["holdout"][0]["origin_m"] = bad["training"][0]["origin_m"]
        dump(self.file, bad)
        out = self.d / "blocked"
        p = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).with_name("gate.py")),
                "--config",
                str(self.file),
                "--out",
                str(out),
                "--correct",
                "--strict",
            ],
            check=False,
        )
        self.assertEqual(p.returncode, 2)
        self.assertEqual(read(out / "metrics.json")["state"], "UNVERIFIED")
        self.assertFalse((out / "freeze.json").exists())
        self.assertFalse((out / "candidate.glb").exists())

    def test_single_view_is_diagnostic(self):
        self.cfg.pop("holdout")
        out = self.d / "single"
        result = run(self.cfg, out, correct=True)
        self.assertEqual(result["state"], "UNVERIFIED")
        self.assertIn("missing_holdout", result["flags"])
        self.assertIsNone(read(out / "lidar_skeleton.json")["holdout"])
        self.assertFalse((out / "freeze.json").exists())

    def test_holdout_disagrees(self):
        f = self.d / "holdout.npy"
        points = np.load(f)
        # The second survey belongs to a different ceiling, so a training-only fix must fail.
        points[:, 2] *= 1.1
        np.save(f, points)
        out = self.d / "holdout_regression"
        result = run(self.cfg, out, correct=True)
        self.assertFalse(result["patch"]["accepted"])
        self.assertTrue((out / "rejected.glb").exists())
        self.assertFalse((out / "scene_web.glb").exists())

    def test_round_trip_and_harness(self):
        original = sha(self.cfg["model"])
        out = self.d / "fix"
        result = run(self.cfg, out, correct=True)
        self.assertEqual(sha(self.cfg["model"]), original)
        self.assertEqual(result["state"], "PASS")
        self.assertTrue(result["patch"]["accepted"])
        self.assertTrue(result["metrics"]["critical"][0]["ok"])
        self.assertLess(result["metrics"]["forward"]["p90"], 0.005)
        self.assertLess(result["metrics"]["reverse"]["p90"], 0.05)
        self.assertEqual(read(out / "freeze.json")["geometry_sha256"], sha(out / "scene_web.glb"))
        mesh = model(out / "error_heatmap_3d.glb", np.eye(4), np.array(self.cfg["roi"]))
        self.assertAlmostEqual(mesh[0][:, :, 2].max(), 2.7, places=3)
        with self.assertRaises(FileExistsError):
            run(self.cfg, out)
        # Stand in for two RGB generations with known models. No Codex or service call.
        workspace = self.d / "rgb"
        workspace.mkdir()
        hook = MetricReview(self.file, workspace, False)
        rounds = []

        def generate(name, prompt):
            self.assertIn("cells.json", prompt)
            rounds.append(name)
            shutil.copyfile(
                self.cfg["model"] if len(rounds) == 1 else out / "scene_web.glb", workspace / "scene.glb"
            )

        hook.geometry("test", generate, lambda: None, 1)
        self.assertEqual(rounds, ["geometry", "geometry_refine_1"])
        shutil.copyfile(workspace / "scene.glb", workspace / "scene_web.glb")
        state = {}
        hook.finish("export", state)
        self.assertEqual(state["metric_gate"]["state"], "PASS")


if __name__ == "__main__":
    unittest.main(verbosity=2)
