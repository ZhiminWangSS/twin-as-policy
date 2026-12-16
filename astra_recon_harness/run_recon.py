#!/usr/bin/env python3
"""Astra Coding-Based Real2Sim Scene Reconstruction Harness.

Standardized 3-round progressive pipeline with freeze contracts & hard gates:
  Stage 0 (prep)     : Fetch Amap z18/z19 satellite+vector tiles (with z19 blank-tile detection)
                       & extract timestamped keyframes/contact sheets while preserving raw .mp4 access.
  Round 1 (spatial)  : GPT-6.3 Astra + subagent review -> freeze spatial/geographic manifest.
  Round 2 (geometry) : GPT-6.3 Astra + subagent review -> refine fine object/indoor geometry (0 nav regression).
  Round 3 (shading)  : GPT-6.3 Astra + subagent review -> Cycles AgX lighting & natural procedural textures
                       (hard SHA-256 freeze assertion on campus_manifest.json).
  Stage 4 (export)   : Headless Blender Draco+WebP web GLB (<8 MB) + 1m 3D BVH traversability grid.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import subprocess
import sys
import urllib.request
from io import BytesIO
from pathlib import Path
from typing import Dict, List, Optional

from prompts import (
    build_round1_spatial_prompt,
    build_round2_geometry_prompt,
    build_round3_shading_prompt,
)

STAGES = ("prep", "spatial", "geometry", "shading", "export")
DEFAULT_BLENDER = shutil.which("blender") or "/opt/homebrew/bin/blender"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_state(out_dir: Path) -> dict:
    p = out_dir / ".harness_state.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"completed_stages": [], "frozen": {}}


def save_state(out_dir: Path, state: dict) -> None:
    (out_dir / ".harness_state.json").write_text(
        json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def _is_placeholder_tile(img) -> bool:
    """Detect Amap missing-imagery placeholder tiles (very low color variance)."""
    import numpy as np

    arr = np.asarray(img.convert("RGB"), dtype=np.float32)
    return float(arr.std()) < 10.0


def fetch_amap_tiles(out_dir: Path, lat: float, lon: float, grid_radius: int = 2) -> dict:
    from PIL import Image

    amap_dir = out_dir / "amap_ref"
    amap_dir.mkdir(parents=True, exist_ok=True)
    cached_meta = amap_dir / "amap_geo_calibration.json"
    if cached_meta.exists() and (amap_dir / "amap_satellite_z18.png").exists():
        meta = json.loads(cached_meta.read_text(encoding="utf-8"))
        meta.setdefault("recommended_zoom", "z18")
        print(f"[AMAP] Reusing pre-fetched Amap tiles in {amap_dir}", flush=True)
        return meta
    headers = {"User-Agent": "Mozilla/5.0"}
    meta_out: Dict[str, object] = {
        "center_lat_gcj02": lat,
        "center_lon_gcj02": lon,
        "north_direction": "UP (+Y in Blender corresponds to North, +X corresponds to East)",
        "zooms": {},
    }

    for z in (18, 19):
        n = 2.0 ** z
        lat_rad = math.radians(lat)
        cx = int((lon + 180.0) / 360.0 * n)
        cy = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
        size = (2 * grid_radius + 1) * 256
        sat = Image.new("RGB", (size, size))
        lbl = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        vec = Image.new("RGB", (size, size)) if z == 18 else None

        ok_sat = ok_lbl = ok_vec = blank_sat = 0
        for dy in range(-grid_radius, grid_radius + 1):
            for dx in range(-grid_radius, grid_radius + 1):
                tx, ty = cx + dx, cy + dy
                px, py = (dx + grid_radius) * 256, (dy + grid_radius) * 256
                try:
                    req = urllib.request.Request(
                        f"https://webst01.is.autonavi.com/appmaptile?style=6&x={tx}&y={ty}&z={z}",
                        headers=headers,
                    )
                    with urllib.request.urlopen(req, timeout=8) as r:
                        tile = Image.open(BytesIO(r.read())).convert("RGB")
                        if _is_placeholder_tile(tile):
                            blank_sat += 1
                        sat.paste(tile, (px, py))
                        ok_sat += 1
                except Exception:
                    pass
                try:
                    req = urllib.request.Request(
                        f"https://webst02.is.autonavi.com/appmaptile?style=8&x={tx}&y={ty}&z={z}",
                        headers=headers,
                    )
                    with urllib.request.urlopen(req, timeout=8) as r:
                        lbl.paste(Image.open(BytesIO(r.read())).convert("RGBA"), (px, py))
                        ok_lbl += 1
                except Exception:
                    pass
                if vec is not None:
                    try:
                        req = urllib.request.Request(
                            f"https://webrd01.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=2&style=8&x={tx}&y={ty}&z={z}",
                            headers=headers,
                        )
                        with urllib.request.urlopen(req, timeout=8) as r:
                            tile = Image.open(BytesIO(r.read())).convert("RGB").resize(
                                (256, 256), Image.Resampling.LANCZOS
                            )
                            vec.paste(tile, (px, py))
                            ok_vec += 1
                    except Exception:
                        pass

        sat.save(amap_dir / f"amap_satellite_z{z}.png")
        comp = sat.convert("RGBA")
        comp.alpha_composite(lbl)
        comp.convert("RGB").save(amap_dir / f"amap_satellite_labeled_z{z}.png")
        if vec is not None:
            vec.save(amap_dir / f"amap_vector_z{z}.png")

        mpp = 156543.03392 * math.cos(lat_rad) / (2 ** z)
        meta_out["zooms"][f"z{z}"] = {
            "zoom": z,
            "tile_x_range": [cx - grid_radius, cx + grid_radius],
            "tile_y_range": [cy - grid_radius, cy + grid_radius],
            "image_px": [size, size],
            "meters_per_pixel": round(mpp, 5),
            "coverage_meters": [round(size * mpp, 2), round(size * mpp, 2)],
            "tiles_fetched": {"satellite": ok_sat, "labels": ok_lbl, "vector": ok_vec},
            "blank_placeholder_tiles": blank_sat,
            "usable": ok_sat > 0 and blank_sat == 0,
        }

    # Primary recommended zoom (fallback cleanly to z18 when z19 has blank placeholders)
    z19_ok = meta_out["zooms"]["z19"]["usable"]
    meta_out["recommended_zoom"] = "z19" if z19_ok else "z18"
    (amap_dir / "amap_geo_calibration.json").write_text(
        json.dumps(meta_out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return meta_out


def probe_video_info(video_path: Path) -> dict:
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height:format=duration",
            "-of",
            "json",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    info = json.loads(probe.stdout)
    stream = (info.get("streams") or [{}])[0]
    w = int(stream.get("width", 0))
    h = int(stream.get("height", 0))
    duration = float(info.get("format", {}).get("duration", 0.0))
    auto_360 = w >= 2048 and h > 0 and abs((w / h) - 2.0) < 0.08
    return {"width": w, "height": h, "duration_s": round(duration, 2), "auto_detected_360": auto_360}


def extract_video_frames(video_path: Path, out_dir: Path, n_frames: int = 64, is_360: bool = False) -> dict:
    from PIL import Image, ImageDraw

    frames_dir = out_dir / "real_video_frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    info = probe_video_info(video_path)
    duration = info["duration_s"]

    if is_360:
        # Extract 4-way undistorted rectilinear quad views (Front/Right/Back/Left, 90° FOV)
        # using ffmpeg v360=e:flat so GPT sees left/right walls, signage, curbs & behind clearly.
        n_quads = min(n_frames, 36)
        filter_complex = (
            "[0:v]split=4[v0][v1][v2][v3];"
            "[v0]v360=e:flat:yaw=0:pitch=-5:h_fov=90:v_fov=62:w=640:h=420[f];"
            "[v1]v360=e:flat:yaw=90:pitch=-5:h_fov=90:v_fov=62:w=640:h=420[r];"
            "[v2]v360=e:flat:yaw=180:pitch=-5:h_fov=90:v_fov=62:w=640:h=420[b];"
            "[v3]v360=e:flat:yaw=-90:pitch=-5:h_fov=90:v_fov=62:w=640:h=420[l];"
            "[f][r][l][b]xstack=inputs=4:layout=0_0|w0_0|0_h0|w0_h0[out]"
        )
        for i in range(n_quads):
            ts = (i + 0.5) * (duration / n_quads)
            mm, ss = divmod(int(ts), 60)
            out = frames_dir / f"quad_{i + 1:02d}_{mm:02d}m{ss:02d}s.jpg"
            if not out.exists():
                subprocess.run(
                    [
                        "ffmpeg",
                        "-y",
                        "-ss",
                        f"{ts:.2f}",
                        "-i",
                        str(video_path),
                        "-filter_complex",
                        filter_complex,
                        "-map",
                        "[out]",
                        "-frames:v",
                        "1",
                        "-q:v",
                        "2",
                        str(out),
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=True,
                )
                # Burn directional labels (F/R/L/B) cleanly onto each quad view
                im = Image.open(out).convert("RGB")
                draw = ImageDraw.Draw(im)
                for lbl, (lx, ly) in (("FRONT 0°", (10, 8)), ("RIGHT +90°", (650, 8)), ("LEFT -90°", (10, 428)), ("BACK 180°", (650, 428))):
                    draw.rectangle([lx - 4, ly - 2, lx + 92, ly + 18], fill=(0, 0, 0))
                    draw.text((lx, ly), lbl, fill=(110, 231, 255))
                im.save(out, quality=90)

        quad_files = sorted(frames_dir.glob("quad_*.jpg"))
        sheets = []
        # 2x2 grid of quad frames per contact sheet (4 timestamps = 16 rectilinear views per sheet)
        for s_idx in range(math.ceil(len(quad_files) / 4)):
            chunk = quad_files[s_idx * 4 : (s_idx + 1) * 4]
            tw, th = 960, 630
            sheet = Image.new("RGB", (tw * 2, th * 2), (18, 18, 18))
            draw = ImageDraw.Draw(sheet)
            for j, fp in enumerate(chunk):
                im = Image.open(fp).resize((tw, th), Image.Resampling.LANCZOS)
                r, c = divmod(j, 2)
                sheet.paste(im, (c * tw, r * th))
                label = fp.stem.replace("quad_", "#")
                draw.rectangle([c * tw + tw - 170, r * th + 6, c * tw + tw - 8, r * th + 30], fill=(0, 0, 0))
                draw.text((c * tw + tw - 162, r * th + 11), label, fill=(255, 255, 100))
            out_sheet = frames_dir / f"contact_sheet_360_{s_idx + 1}.jpg"
            sheet.save(out_sheet, quality=90)
            sheets.append(out_sheet.name)
        return {**info, "is_360": True, "frames": len(quad_files), "sheets": sheets}

    for i in range(n_frames):
        ts = (i + 0.5) * (duration / n_frames)
        mm, ss = divmod(int(ts), 60)
        out = frames_dir / f"frame_{i + 1:02d}_{mm:02d}m{ss:02d}s.jpg"
        if not out.exists():
            subprocess.run(
                ["ffmpeg", "-y", "-ss", f"{ts:.2f}", "-i", str(video_path), "-frames:v", "1", "-q:v", "2", str(out)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=True,
            )

    frame_files = sorted(frames_dir.glob("frame_*.jpg"))
    sheets = []
    for s_idx in range(math.ceil(len(frame_files) / 16)):
        chunk = frame_files[s_idx * 16 : (s_idx + 1) * 16]
        tw, th = 480, 272
        sheet = Image.new("RGB", (tw * 4, th * 4), (20, 20, 20))
        draw = ImageDraw.Draw(sheet)
        for j, fp in enumerate(chunk):
            im = Image.open(fp).resize((tw, th), Image.Resampling.LANCZOS)
            r, c = divmod(j, 4)
            sheet.paste(im, (c * tw, r * th))
            label = fp.stem.replace("frame_", "#")
            draw.rectangle([c * tw + 6, r * th + 6, c * tw + 165, r * th + 30], fill=(0, 0, 0))
            draw.text((c * tw + 12, r * th + 11), label, fill=(255, 255, 100))
        out_sheet = frames_dir / f"contact_sheet_{s_idx + 1}.jpg"
        sheet.save(out_sheet, quality=90)
        sheets.append(out_sheet.name)

    return {**info, "is_360": False, "frames": len(frame_files), "sheets": sheets}


def run_codex_round(
    round_name: str,
    prompt: str,
    out_dir: Path,
    video_path: Path,
    model: str,
    dry_run: bool,
) -> None:
    report_path = out_dir / f".harness_{round_name}_report.txt"
    cmd = [
        "codex",
        "exec",
        "--skip-git-repo-check",
        "-m",
        model,
        "-c",
        'approval_policy="never"',
        "-s",
        "workspace-write",
        "--add-dir",
        str(video_path.parent),
        "-C",
        str(out_dir),
        "-o",
        str(report_path),
        "-",
    ]
    if dry_run:
        print(f"\n[DRY-RUN] Round '{round_name}' command:\n  {' '.join(cmd)}")
        print(f"[DRY-RUN] Prompt length: {len(prompt)} chars")
        prompt_preview = out_dir / f".dryrun_prompt_{round_name}.txt"
        out_dir.mkdir(parents=True, exist_ok=True)
        prompt_preview.write_text(prompt, encoding="utf-8")
        print(f"[DRY-RUN] Saved prompt preview to {prompt_preview}")
        return

    print(f"\n=== Running Codex ({model}) — Round: {round_name} ===", flush=True)
    res = subprocess.run(cmd, input=prompt, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Codex round '{round_name}' failed with exit code {res.returncode}")


def verify_gate(stage: str, out_dir: Path, state: dict, dry_run: bool) -> None:
    if dry_run:
        print(f"[DRY-RUN] Skipping live gate verification for '{stage}'.")
        return

    from PIL import Image

    manifest_path = out_dir / "campus_manifest.json"
    if stage == "spatial":
        for req in ("reconstruct_scene.py", "campus_manifest.json", "render_ortho_amap.png", "review_round_1.md"):
            p = out_dir / req
            if not p.exists() or p.stat().st_size == 0:
                raise RuntimeError(f"Gate 1 failed: missing required artifact {req}")
        json.loads(manifest_path.read_text(encoding="utf-8"))
        with Image.open(out_dir / "render_ortho_amap.png") as im:
            im.verify()
        state["frozen"]["manifest_sha256"] = sha256_file(manifest_path)
        print(f"[GATE 1 PASS] Frozen campus_manifest.json SHA-256: {state['frozen']['manifest_sha256'][:16]}...")

    elif stage == "geometry":
        for req in ("geometry_comparison.png", "review_round_2.md", "scene.blend", "scene.glb"):
            p = out_dir / req
            if not p.exists() or p.stat().st_size == 0:
                raise RuntimeError(f"Gate 2 failed: missing required artifact {req}")
        with Image.open(out_dir / "geometry_comparison.png") as im:
            im.verify()
        state["frozen"]["manifest_sha256"] = sha256_file(manifest_path)
        print("[GATE 2 PASS] Geometry, comparison sheet, and Round 2 review verified.")

    elif stage == "shading":
        for req in ("review_surfaces.png", "review_round_3.md", "calibration_comparison.png"):
            p = out_dir / req
            if not p.exists() or p.stat().st_size == 0:
                raise RuntimeError(f"Gate 3 failed: missing required artifact {req}")
        expected_sha = state.get("frozen", {}).get("manifest_sha256")
        actual_sha = sha256_file(manifest_path)
        if expected_sha and actual_sha != expected_sha:
            raise RuntimeError(
                f"Gate 3 REGRESSION: campus_manifest.json changed during shading round! "
                f"expected={expected_sha[:12]} actual={actual_sha[:12]}"
            )
        print("[GATE 3 PASS] Zero-regression manifest freeze verified & photorealistic renders complete.")


def run_export_stage(out_dir: Path, blender_bin: str, dry_run: bool) -> None:
    """Export Draco+WebP web GLB and 3D BVH traversability grid using repo template if present."""
    exporter = out_dir / "export_web_twin_and_traversability.py"
    if not exporter.exists():
        # Reuse canonical exporter from sibling blender_tsinghua_harbor if available
        repo_root = Path(__file__).resolve().parent.parent
        ref_exporter = repo_root / "blender_tsinghua_harbor" / "export_web_twin_and_traversability.py"
        if dry_run:
            print(f"[DRY-RUN] Would run Draco+WebP GLB & 3D BVH traversability export in {out_dir}")
            return
        if ref_exporter.exists():
            src = ref_exporter.read_text(encoding="utf-8")
            src = src.replace(
                'Path("/Users/zhiminwang/Documents/workplace/mmlab/研究方向/VLN/sites/twin-as-policy/blender_tsinghua_harbor")',
                f'Path("{out_dir}")',
            )
            src = src.replace("tsinghua_info_harbor.blend", "scene.blend")
            src = src.replace("tsinghua_info_harbor.glb", "scene.glb")
            src = src.replace("tsinghua_info_harbor_web.glb", "scene_web.glb")
            exporter.write_text(src, encoding="utf-8")
        else:
            raise RuntimeError(f"Missing exporter script in {out_dir}")

    cmd = [blender_bin, "--factory-startup", "-b", "--python", str(exporter)]
    if dry_run:
        print(f"[DRY-RUN] Stage 'export' command:\n  {' '.join(cmd)}")
        return
    res = subprocess.run(cmd, cwd=out_dir)
    if res.returncode != 0:
        raise RuntimeError(f"Export stage failed with exit code {res.returncode}")
    print("[STAGE 4 PASS] Exported web Draco GLB and 3D BVH traversability grid.")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Astra Coding-Based Real2Sim Scene Reconstruction Harness")
    parser.add_argument("--video", required=True, help="Path to original walkthrough .mp4 video")
    parser.add_argument("--site", required=True, help="Site name (e.g., '深圳清华信息港')")
    parser.add_argument("--focus", default="核心建筑与主题园区", help="Focus zone description")
    parser.add_argument("--lat", type=float, required=True, help="GCJ-02 latitude center")
    parser.add_argument("--lon", type=float, required=True, help="GCJ-02 longitude center")
    parser.add_argument("--out", required=True, help="Output scene directory")
    parser.add_argument("--indoor", action="store_true", help="Enable high-precision indoor modeling & review")
    parser.add_argument(
        "--is-360",
        action="store_true",
        help="Treat video as 2:1 equirectangular 360° (auto-detected if 2:1 >=2048px) and extract 4-way rectilinear quad views via ffmpeg v360",
    )
    parser.add_argument("--frames", type=int, default=64, help="Number of contact-sheet keyframes to pre-extract")
    parser.add_argument("--model", default="gpt-6.3-astra", help="Codex model name")
    parser.add_argument("--blender", default=DEFAULT_BLENDER, help="Blender binary path")
    parser.add_argument(
        "--stages",
        default="prep,spatial,geometry,shading,export",
        help="Comma-separated stages to run (subset of: prep,spatial,geometry,shading,export)",
    )
    parser.add_argument("--dry-run", action="store_true", help="Print commands & save prompts without running Codex/Blender")
    parser.add_argument("--metric-config", help="Enable LiDAR supervision with an anchored metric_gate JSON")
    parser.add_argument("--metric-refine-rounds", type=int, choices=range(4), default=0,
                        help="Extra RGB geometry rounds using only training scans (0 to 3)")
    args = parser.parse_args(argv)
    if args.metric_refine_rounds and not args.metric_config:
        parser.error("--metric-refine-rounds requires --metric-config")

    video_path = Path(args.video).expanduser().resolve()
    if not video_path.exists():
        print(f"ERROR: Video not found: {video_path}", file=sys.stderr)
        return 2

    out_dir = Path(args.out).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    state = load_state(out_dir)
    selected = [s.strip() for s in args.stages.split(",") if s.strip()]
    for s in selected:
        if s not in STAGES:
            print(f"ERROR: Unknown stage '{s}'. Valid: {STAGES}", file=sys.stderr)
            return 2

    metric = None
    if args.metric_config:
        from metric_gate.hook import MetricReview
        metric = MetricReview(args.metric_config, out_dir, args.dry_run)
        stages = [s for s in ("geometry", "shading", "export") if s in selected]
        if not stages:
            parser.error("--metric-config needs a geometry, shading or export stage")
        final_metric_stage = stages[-1]
        if not args.dry_run:
            state["metric_gate"] = {"state": "PENDING"}
            state["completed_stages"] = [s for s in state["completed_stages"]
                                         if STAGES.index(s) < STAGES.index(stages[0])]
            save_state(out_dir, state)

    # Detect 360° equirectangular automatically if not explicitly set
    is_360 = bool(args.is_360)
    if not is_360:
        try:
            vinfo = probe_video_info(video_path)
            if vinfo["auto_detected_360"]:
                is_360 = True
                print(f"[AUTO-360] Detected 2:1 panoramic video ({vinfo['width']}x{vinfo['height']}), enabling 4-way rectilinear extraction.")
        except Exception:
            pass

    # Stage 0: Prep
    if "prep" in selected:
        if args.dry_run:
            mode_str = "360° 4-way rectilinear quads (v360=e:flat)" if is_360 else f"{args.frames} standard frames"
            print(f"[DRY-RUN] Stage 'prep': fetch Amap z18/z19 @ ({args.lat}, {args.lon}) & extract {mode_str} from {video_path}")
        else:
            amap_meta = fetch_amap_tiles(out_dir, args.lat, args.lon)
            vid_meta = extract_video_frames(video_path, out_dir, args.frames, is_360=is_360)
            state["amap"] = amap_meta
            state["video"] = {"path": str(video_path), **vid_meta}
            if "prep" not in state["completed_stages"]:
                state["completed_stages"].append("prep")
            save_state(out_dir, state)
            print(
                f"[PREP DONE] Video {vid_meta['duration_s']}s (360={is_360}, {vid_meta['frames']} frames) | "
                f"Amap recommended={amap_meta['recommended_zoom']}"
            )

    amap_meta_path = out_dir / "amap_ref" / "amap_geo_calibration.json"
    if amap_meta_path.exists():
        amap_summary = amap_meta_path.read_text(encoding="utf-8")
    else:
        amap_summary = f"GCJ-02 center=({args.lat}, {args.lon}), North=+Y, East=+X (prep pending)"

    # Round 1: Spatial & Geographic Consistency
    if "spatial" in selected:
        p1 = build_round1_spatial_prompt(args.site, args.focus, video_path, out_dir, args.blender, amap_summary, args.indoor, is_360=is_360)
        run_codex_round("spatial", p1, out_dir, video_path, args.model, args.dry_run)
        verify_gate("spatial", out_dir, state, args.dry_run)
        if not args.dry_run:
            if "spatial" not in state["completed_stages"]:
                state["completed_stages"].append("spatial")
            save_state(out_dir, state)

    # Round 2: Object Geometry & Indoor Fidelity
    if "geometry" in selected:
        manifest_sha = state.get("frozen", {}).get("manifest_sha256", "pending-round-1")
        p2 = build_round2_geometry_prompt(
            args.site, args.focus, video_path, out_dir, args.blender, amap_summary, args.indoor, manifest_sha, is_360=is_360
        )
        def generate_geometry(name, prompt):
            run_codex_round(name, prompt, out_dir, video_path, args.model, args.dry_run)

        def verify_geometry():
            verify_gate("geometry", out_dir, state, args.dry_run)

        if metric:
            metric.geometry(p2, generate_geometry, verify_geometry, args.metric_refine_rounds)
            if final_metric_stage == "geometry":
                metric.finish("geometry", state)
        else:
            generate_geometry("geometry", p2)
            verify_geometry()
        if not args.dry_run:
            if "geometry" not in state["completed_stages"]:
                state["completed_stages"].append("geometry")
            save_state(out_dir, state)

    # Round 3: Photorealistic Lighting & Natural Surface Textures
    if "shading" in selected:
        manifest_sha = state.get("frozen", {}).get("manifest_sha256", "pending-round-2")
        p3 = build_round3_shading_prompt(
            args.site, args.focus, video_path, out_dir, args.blender, amap_summary, manifest_sha, is_360=is_360
        )
        run_codex_round("shading", p3, out_dir, video_path, args.model, args.dry_run)
        verify_gate("shading", out_dir, state, args.dry_run)
        if metric and final_metric_stage == "shading":
            metric.finish("shading", state)
        if not args.dry_run:
            if "shading" not in state["completed_stages"]:
                state["completed_stages"].append("shading")
            save_state(out_dir, state)

    # Stage 4: Draco Web GLB + 3D BVH Traversability Export
    if "export" in selected:
        run_export_stage(out_dir, args.blender, args.dry_run)
        if metric and final_metric_stage == "export":
            metric.finish("export", state)
        if not args.dry_run:
            if "export" not in state["completed_stages"]:
                state["completed_stages"].append("export")
            save_state(out_dir, state)

    print("\nHarness run finished cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
