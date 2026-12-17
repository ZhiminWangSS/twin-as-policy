# Astra Coding-Based Real2Sim Reconstruction Harness

A standardized, freeze-gated 3-round reconstruction harness for turning a real-world walkthrough video + Amap (高德地图) satellite reference into a navigation-ready Blender Digital Twin (`campus_manifest.json`, `.blend`, Draco Web `.glb`, and 3D BVH `traversability_grid.json`) using **GPT-6.3 Astra** with mandatory independent subagent reviews.

## Pipeline Stages

| Stage | Goal | Freeze / Gate |
| :--- | :--- | :--- |
| `prep` | Fetch Amap `z18`/`z19` tiles (with automatic `z19` blank-tile detection) + extract timestamped keyframes & contact sheets while mounting the raw `.mp4` directly for GPT | Writes `amap_ref/amap_geo_calibration.json` + `real_video_frames/` |
| `spatial` (Round 1) | Exact spatial & geographic consistency (building footprints, North-up alignment, navigation graph) + Subagent Review 1 | Verifies `render_ortho_amap.png`, `review_round_1.md`, 0 clearance flags; **freezes `campus_manifest.json` SHA-256** |
| `geometry` (Round 2) | Video-faithful object geometry, landmarks, signage & optional high-precision indoor rooms + Subagent Review 2 | Verifies `geometry_comparison.png`, `review_round_2.md`, `.blend`/`.glb`, 0 nav regressions |
| `shading` (Round 3) | Cycles AgX daylight, glass reflections, natural procedural ground/interior textures & WebGL texture baking + Subagent Review 3 | **Hard SHA-256 check** ensuring zero geometric regression on `campus_manifest.json` + verifies `review_surfaces.png` |
| `export` | Export Draco+WebP web GLB (`< 8 MB`) + 1.0 m 3D BVH raycast traversability grid & overlay | Outputs `scene_web.glb`, `traversability_grid.json`, `traversability_overlay.png` |

## Quickstart

```bash
# Dry-run to inspect generated round prompts and exact commands
python3 astra_recon_harness/run_recon.py \
  --video ~/Downloads/walkthrough.mp4 \
  --site "深圳清华信息港" \
  --focus "科研楼与主题园区" \
  --lat 22.5530 --lon 113.9471 \
  --out ./scenes/demo_campus \
  --indoor --dry-run

# Full 3-round run + export
python3 astra_recon_harness/run_recon.py \
  --video ~/Downloads/walkthrough.mp4 \
  --site "深圳清华信息港" \
  --focus "科研楼与主题园区" \
  --lat 22.5530 --lon 113.9471 \
  --out ./scenes/demo_campus \
  --indoor

# Resume from Round 3 (shading) only
python3 astra_recon_harness/run_recon.py \
  --video ~/Downloads/walkthrough.mp4 \
  --site "深圳清华信息港" \
  --lat 22.5530 --lon 113.9471 \
  --out ./scenes/demo_campus \
  --stages shading,export
```

## Workspace Skill
Paired with `.agents/skills/astra-scene-recon/SKILL.md` so Antigravity acts as **Leader**, orchestrating `run_recon.py` and visually inspecting each round's comparison sheet before advancing to the next round.

## Optional LiDAR metric gate

See [the offline metric gate guide](metric_gate/README.md) for an RGB geometry round with a fixed registration, training-only LiDAR feedback and a final independent check. The standalone example runs locally without model calls.
