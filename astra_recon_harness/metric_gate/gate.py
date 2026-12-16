"""Offline metric gate for the TwinBridge Blender/Three.js workflow."""

import argparse
import resource
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

import repair
from data import HERE, align, dump, matrix, model, read, rigid, scans, sha, surface
from heat import cut, glb, heat_mesh
from measure import anchors, evaluate, quant, validate_inputs
from plots import charts


def config(file, override=None):
    file = Path(file).resolve()
    cfg = read(file)

    def path(f):
        return str((file.parent / f).resolve())

    cfg.setdefault("holdout", [])
    for k in ("training", "holdout"):
        for s in cfg[k]:
            s["path"] = path(s["path"])
    cfg["model"] = path(cfg["model"])
    if cfg.get("navigation"):
        cfg["navigation"] = path(cfg["navigation"])
    if override:
        cfg["enu_from_local"] = matrix(cfg).tolist()
        cfg.pop("navigation", None)
        cfg["model"] = str(Path(override).resolve())
    roi = np.asarray(cfg["roi"], float)
    if roi.shape != (6,) or not (np.isfinite(roi).all() and (roi[3:] > roi[:3]).all()):
        raise ValueError("invalid region")
    if not isinstance(cfg.get("editable", []), list) or not all(
        isinstance(k, str) for k in cfg.get("editable", [])
    ):
        raise ValueError("editable must be a list of exact object names")
    if not 0.01 <= cfg.get("sample_m", 0.06) <= 0.15:
        raise ValueError("invalid step")
    if not 0 < cfg.get("min_coverage", 0.25) <= 1:
        raise ValueError("invalid minimum coverage")
    if cfg.get("environment", "indoor") not in ("indoor", "outdoor"):
        raise ValueError("unknown environment")
    return cfg


def checks(cfg, m):
    limit = 0.5 if cfg.get("environment") == "outdoor" else 0.20
    issues = []
    for key in ("forward", "reverse", "xy"):
        if m[key]["n"] < 80 or m[key]["p90"] > limit:
            issues.append(key + "_p90")
    if m["coverage"] < cfg.get("min_coverage", 0.25):
        issues.append("coverage")
    if m["conflicts"] > max(10, m["reverse"]["n"] * 0.02):
        issues.append("view_conflict")
    for key, threshold in cfg.get("layer_limits_m", {}).items():
        v = m["layers"][key]
        if v["n"] < 30 or v["abs_p90"] > threshold:
            issues.append(key + "_p90")
    issues.extend("critical:" + r["name"] for r in m["critical"] if not r["ok"])
    return issues


def training_guide(cfg, folder):
    """For the existing RGB harness only. Do not open the holdout or estimate a new pose."""
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    if any(folder.iterdir()):
        raise FileExistsError("guide output must be empty")
    if "local_from_scan" not in cfg:
        raise ValueError("freeze local_from_scan before iterative reconstruction")
    M = rigid(cfg["local_from_scan"])
    if not anchors(cfg, M)["verified"]:
        raise ValueError("independent controls not verified")
    train = scans(cfg, "training")
    validate_inputs(train, [])
    if any(s["faults"] for s in train):
        raise ValueError("unverified training input")
    T = matrix(cfg)
    roi = np.array(cfg["roi"])
    mesh = model(cfg["model"], T, roi)
    fit = evaluate(cfg, mesh, train, M)
    scores = fit["metrics"]
    failures = checks(cfg, scores)
    dump(folder / "training.json", scores)
    dump(folder / "lidar_skeleton.json", fit["skeleton"])
    charts(folder, cfg, cut(mesh[0], roi)[0], fit, "拟合组 · 不用于验收")
    guide = {
        "scope": "training_only",
        "failed_checks": failures,
        "roi": roi,
        "enu_from_local": T,
        "p90_limit_m": 0.5 if cfg.get("environment") == "outdoor" else 0.2,
        "layer_limits_m": cfg.get("layer_limits_m", {}),
        "editable": cfg.get("editable", []),
        "proposals": repair.options(cfg, scores),
        "model_sha256": sha(cfg["model"]),
    }
    dump(folder / "guide.json", guide)
    return guide


def run(cfg, folder, correct=False, codex=None, blend=None, blender="blender"):
    started = time.perf_counter()
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    if any(folder.iterdir()):
        raise FileExistsError("select an empty report folder to avoid mixing versions")
    T = matrix(cfg)
    roi = np.array(cfg["roi"])
    path = Path(cfg["model"])
    train = scans(cfg, "training")
    test = scans(cfg, "holdout") if cfg.get("holdout") else []
    baseline = validate_inputs(train, test)
    mesh = model(path, T, roi)
    s, _ = surface(mesh[0], roi, 0.065)
    M, reg = align(train, s, cfg)
    control = anchors(cfg, M)
    flags = sorted({f for t in train + test for f in t["faults"]})
    if not reg["accepted"]:
        flags.append("ambiguous_pose")
    if not control["verified"]:
        flags.append("independent_controls")
    if not test:
        flags.append("missing_holdout")
    elif baseline < max(0.35, cfg.get("min_baseline_m", 0.5)):
        flags.append("viewpoint_baseline")
    if reg.get("floor", {}).get("p95_m", 0) > 0.04:
        flags.append("floor_noise")
    print("Alignment", reg["method"], flags, flush=True)
    entries = [
        {"sha256": r["sha"], "points": len(r["p"]), "origin_m": r["origin"], "epoch": r["epoch"]}
        for r in train + test
    ]
    alignment = {
        "local_from_scan": M,
        "enu_from_local": T,
        "enu_from_scan": T @ M,
        "registration": reg,
        "control": control,
        "scans": entries,
        "baseline_m": baseline,
        "training_count": len(train),
    }
    if len(train) == len(test) == 1:
        alignment["raw_cross_scan_1nn_m"] = [
            quant(cKDTree(a["p"]).query(b["p"])[0])
            for a, b in [(train[0], test[0]), (test[0], train[0])]
        ]
    dump(folder / "alignment.json", alignment)
    fit = evaluate(cfg, mesh, train, M)
    dump(folder / "training.json", fit["metrics"])
    proposals = repair.options(cfg, fit["metrics"])
    patch = {
        "source_sha256": sha(path),
        "accepted": False,
        "eligible": not flags,
        "proposals": proposals,
        "moves": [],
        "reason": "blocked" if flags else "no_change",
    }
    candidate = None
    # No holdout data or holdout errors are used to choose a correction.
    if correct and not flags and proposals:
        moves = repair.select(proposals, codex)
        if moves:
            f = folder / "candidate.glb"
            repair.patch(path, f, moves, T, mesh[2])
            trial = model(f, T, roi)
            alt = evaluate(cfg, trial, train, M)
            patch.update(moves=moves, reason="training_regression")
            if repair.better(fit["metrics"], alt["metrics"], moves):
                candidate = (f, trial, alt)
    result = evaluate(cfg, mesh, test, M) if test else fit
    original = result["metrics"]
    if candidate:
        f, trial, alt = candidate
        after = evaluate(cfg, trial, test, M)
        dump(folder / "holdout_comparison.json", {"before": original, "after": after["metrics"]})
        if (
            not checks(cfg, alt["metrics"])
            and not checks(cfg, after["metrics"])
            and repair.better(original, after["metrics"], patch["moves"])
        ):
            patch.update(accepted=True, reason="validated")
            path, mesh, result, fit = f, trial, after, alt
        else:
            patch["reason"] = "holdout_or_threshold_regression"
    dump(folder / "patch.json", patch)
    if (folder / "candidate.glb").exists() and not patch["accepted"]:
        (folder / "candidate.glb").rename(folder / "rejected.glb")
    m = result["metrics"]
    failures = checks(cfg, m) + ["train:" + k for k in checks(cfg, fit["metrics"])]
    status = "UNVERIFIED" if flags else "FAIL" if failures else "PASS"
    labels = {"UNVERIFIED": "仅诊断 · 配准或观测待核验", "FAIL": "超出验收条件", "PASS": "区域几何通过"}
    report = {
        "schema": "tap.metric.1",
        "name": cfg.get("name", "TwinBridge"),
        "state": status,
        "scope": "offline_geometry_only",
        "measured_on": "holdout" if test else "training_only",
        "roi": roi,
        "flags": flags,
        "failed_checks": failures,
        "p90_limit_m": 0.5 if cfg.get("environment") == "outdoor" else 0.2,
        "min_coverage": cfg.get("min_coverage", 0.25),
        "model_sha256": sha(path),
        "convention": "local metres, +Z up, delta = closest model point - measured point; height = matched layer model Z - measured Z",
        "metrics": m,
        "patch": patch,
        "baseline_m": baseline,
        "control": control,
        "registration": reg,
    }
    dump(
        folder / "lidar_skeleton.json",
        {
            "frame": "local",
            "alignment_flags": flags,
            "training": fit["skeleton"],
            "holdout": result["skeleton"] if test else None,
        },
    )
    coords = {
        k: result[k]
        for k in ("p", "q", "delta", "d", "ids", "dz", "bands", "a", "face", "rev", "vis", "conflict")
    }
    np.savez_compressed(folder / "residuals.npz", **coords)
    tri = cut(mesh[0], roi)[0]
    charts(folder, cfg, tri, result, labels[status])
    vertices, colors = heat_mesh(mesh, result, roi)
    glb(folder / "error_heatmap_3d.glb", vertices, colors, T)
    if status == "PASS":
        if blend and patch["accepted"]:
            dest = folder / "review.blend"
            subprocess.run(
                [
                    blender,
                    "-b",
                    "--disable-autoexec",
                    str(Path(blend).resolve()),
                    "--python-exit-code",
                    "1",
                    "-P",
                    str(HERE / "apply_blend.py"),
                    "--",
                    str(folder / "patch.json"),
                    str(dest),
                ],
                check=True,
            )
            if not dest.is_file():
                raise ValueError("Blender did not write the review copy")
        shutil.copyfile(path, folder / "scene_web.glb")
        dump(
            folder / "freeze.json",
            {
                "geometry_sha256": sha(folder / "scene_web.glb"),
                "heatmap_sha256": sha(folder / "error_heatmap_3d.glb"),
                "roi": roi,
                "simulationOnly": True,
                "navigation_rebuild_required": True,
            },
        )
    report.update(compute_seconds=time.perf_counter() - started)
    from viewer import write

    write(folder, report, result, vertices, colors)
    report["seconds"] = time.perf_counter() - started
    report["peak_process_mib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (
        1048576 if sys.platform == "darwin" else 1024
    )
    dump(folder / "metrics.json", report)
    print(
        status,
        "P90 m",
        m["forward"]["p90"],
        m["reverse"]["p90"],
        "coverage",
        m["coverage"],
        "patch",
        patch["reason"],
        flush=True,
    )
    print(
        "Report",
        folder / "report.html",
        round(report["seconds"], 2),
        "s",
        round(report["peak_process_mib"]),
        "MiB",
    )
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--training-only", action="store_true")
    p.add_argument("--model")
    p.add_argument("--strict", action="store_true")
    p.add_argument("--correct", action="store_true")
    p.add_argument("--codex-model")
    p.add_argument("--blend")
    p.add_argument("--blender", default="blender")
    a = p.parse_args()
    cfg = config(a.config, a.model)
    if a.training_only:
        if a.strict or a.correct or a.blend or a.codex_model:
            p.error("training-only does not modify or certify the model")
        training_guide(cfg, a.out)
        return 0
    if (a.blend or a.codex_model) and not a.correct:
        p.error("add --correct to enable repair")
    r = run(cfg, a.out, a.correct, a.codex_model, a.blend, a.blender)
    return 2 if a.strict and r["state"] != "PASS" else 0


if __name__ == "__main__":
    sys.exit(main())
