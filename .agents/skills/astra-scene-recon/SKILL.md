---
name: astra-scene-recon
description: >-
  Leader workflow for Real2Sim 3D Blender scene reconstruction using GPT-6.3 Astra
  from a real-world walkthrough video and Amap (高德地图) satellite reference.
  Activate when the user provides a walkthrough video or asks to reconstruct,
  calibrate, or refine a real campus/indoor-outdoor scene in Blender with
  GPT-6.3 Astra for navigation (Twin as Policy).
---

# Astra Coding-Based Scene Reconstruction (Leader SOP)

Act strictly as **Leader / Orchestrator**: delegate all heavy Blender scene coding, video inspection, and multi-round refinement to **GPT-6.3 Astra (`codex exec -m gpt-6.3-astra`)** via the repo harness, and perform visual acceptance checks between frozen rounds.

## Harness Location
- CLI runner: [run_recon.py](../../../astra_recon_harness/run_recon.py)
- Round prompt templates: [prompts.py](../../../astra_recon_harness/prompts.py)

## Mandatory Rules (Learned from Field Deployments)
1. **Always give GPT direct access to the original `.mp4` video** (`--add-dir <video_parent>`), never rely solely on pre-cut frames.
2. **Always invoke Blender headless with `--factory-startup -b`** (`/opt/homebrew/bin/blender --factory-startup -b`) to avoid macOS startup hangs.
3. **Never skip Amap `z19` blank-tile verification**: `prep` automatically detects placeholder tiles and falls back cleanly to `z18` matched coverage.
4. **Enforce strict round freezing**: once a round passes its gate and visual check, do NOT let subsequent rounds regress earlier frozen invariants (especially `campus_manifest.json` SHA-256 and navigation clearance probes).

## Execution Procedure

### Step 1 — Confirm Inputs
Ensure you have:
- `video`: absolute path to the raw walkthrough `.mp4`
- `site` & `focus`: site name and scanned sub-area (e.g., `"深圳清华信息港"`, `"科研楼与主题园区"`)
- `lat`, `lon`: GCJ-02 coordinates (look up via `search_web` if the user only gave a place name)
- `out`: target output folder (e.g., `sites/twin-as-policy/scenes/<site_slug>`)
- `--indoor`: pass whenever the walkthrough includes indoor rooms, corridors, stairs, or lobbies
- `--is-360`: pass for 2:1 equirectangular 360° exports (e.g., Insta360 X3/X4/X5 Studio H.264 5.7K/4K 360° MP4; also auto-detected when `width/height ≈ 2.0` and `width ≥ 2048`) to automatically unwrap **Front / Right / Left / Back** undistorted 90° rectilinear quad views via `ffmpeg v360=e:flat`

### Step 2 — Run Stage 0 (`prep`)
```bash
python3 sites/twin-as-policy/astra_recon_harness/run_recon.py \
  --video "<video>" --site "<site>" --focus "<focus>" \
  --lat <lat> --lon <lon> --out "<out>" --stages prep
```
Check `amap_ref/amap_geo_calibration.json` (`recommended_zoom`) and `real_video_frames/contact_sheet_1.jpg`.

### Step 3 — Round 1: Spatial & Geographic Consistency (`spatial`)
```bash
python3 sites/twin-as-policy/astra_recon_harness/run_recon.py \
  --video "<video>" --site "<site>" --focus "<focus>" \
  --lat <lat> --lon <lon> --out "<out>" [--indoor] --stages spatial
```
**Leader Visual Gate 1**: Read `<out>/render_ortho_amap.png` alongside `<out>/amap_ref/amap_satellite_labeled_z18.png` and `<out>/review_round_1.md`. Confirm North-up alignment, building footprints, and 0 navigation clearance flags before advancing.

### Step 4 — Round 2: Object Geometry & Indoor Fidelity (`geometry`)
```bash
python3 sites/twin-as-policy/astra_recon_harness/run_recon.py \
  --video "<video>" --site "<site>" --focus "<focus>" \
  --lat <lat> --lon <lon> --out "<out>" [--indoor] --stages geometry
```
**Leader Visual Gate 2**: Read `<out>/geometry_comparison.png` and `<out>/review_round_2.md`. Verify key entrances, canopies, stairs, signage, and indoor furniture match the original video with zero blocked walkways.

### Step 5 — Round 3: Photorealistic Lighting & Natural Surface Textures (`shading`)
```bash
python3 sites/twin-as-policy/astra_recon_harness/run_recon.py \
  --video "<video>" --site "<site>" --focus "<focus>" \
  --lat <lat> --lon <lon> --out "<out>" [--indoor] --stages shading
```
**Leader Visual Gate 3**: Read `<out>/calibration_comparison.png`, `<out>/review_surfaces.png`, and `<out>/review_round_3.md`. The harness automatically asserts zero SHA-256 drift on `campus_manifest.json`.

### Step 6 — Stage 4: Export Web Draco GLB & 3D BVH Traversability (`export`)
```bash
python3 sites/twin-as-policy/astra_recon_harness/run_recon.py \
  --video "<video>" --site "<site>" --focus "<focus>" \
  --lat <lat> --lon <lon> --out "<out>" --stages export
```
Verify `<out>/traversability_overlay.png` and confirm the Draco+WebP web GLB is compact (`< 8 MB`) and loads cleanly in `interactive.html`.

### Fast Single-Command Option
If the user asks to run all stages unattended end-to-end:
```bash
python3 sites/twin-as-policy/astra_recon_harness/run_recon.py \
  --video "<video>" --site "<site>" --focus "<focus>" \
  --lat <lat> --lon <lon> --out "<out>" [--indoor]
```
