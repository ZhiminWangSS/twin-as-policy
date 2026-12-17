"""Prompt templates for the 3-round progressive GPT-6.3 Astra reconstruction harness.

Each round targets a distinct concern (Spatial -> Geometry -> Shading) and enforces:
1. Direct access to the original walkthrough video (.mp4) + Amap GCJ-02 references.
2. Mandatory independent subagent review (review_round_N.md) + refinement before exit.
3. Strict freeze contracts so later rounds never regress earlier verified layers.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional


def _common_header(
    site_name: str,
    focus: str,
    video_path: Path,
    out_dir: Path,
    blender_bin: str,
    amap_meta_summary: str,
    is_360: bool = False,
) -> str:
    pano_note = (
        """- **360° Equirectangular Video Mode (`--is-360`)**: The original `.mp4` is a 2:1 360° panoramic recording (e.g., Insta360 X3/X4/X5).
  * Pre-extracted **4-way undistorted rectilinear quad views** (`Front / Right / Back / Left`, 90° FOV via `ffmpeg v360=e:flat`) are in `./real_video_frames/quad_*.jpg` and `./real_video_frames/contact_sheet_360_*.jpg`.
  * To inspect ANY landmark, side wall, ceiling, floor curb, or doorway at any timestamp `TS` and heading `YAW` (`0`=front, `90`=right, `180`=back, `-90`=left) / `PITCH` (`-15`=floor/curbs, `+15`=upper facade), run:
    `ffmpeg -y -ss <TS> -i "<video>" -vf "v360=e:flat:yaw=<YAW>:pitch=<PITCH>:h_fov=90:v_fov=65:w=960:h=640" -frames:v 1 out.jpg`"""
        if is_360
        else "- Pre-extracted timestamped keyframes & contact sheets: `./real_video_frames/`"
    )
    return f"""You are GPT-6.3 Astra executing a stage of the **Astra Coding-Based Real2Sim Reconstruction Harness** for robot navigation ('Twin as Policy').

### Target Site & Reference Inputs
- Site: **{site_name}** (Focus: {focus})
- Working directory: `{out_dir}`
- Original walkthrough video (READ DIRECTLY with video-understanding / ffmpeg as needed): `{video_path}`
{pano_note}
- Amap (高德地图) metric satellite + labeled + Chinese vector references: `./amap_ref/`
  {amap_meta_summary}
- Blender executable (ALWAYS invoke with `--factory-startup -b`; on NVIDIA GPU servers prefer Cycles OPTIX/CUDA if available, otherwise CPU + OIDN):
  `{blender_bin} --factory-startup -b --python reconstruct_scene.py`
"""


def build_round1_spatial_prompt(
    site_name: str,
    focus: str,
    video_path: Path,
    out_dir: Path,
    blender_bin: str,
    amap_meta_summary: str,
    indoor: bool,
    is_360: bool = False,
) -> str:
    indoor_clause = (
        "- Include indoor walkthrough zones (lobbies, corridors, stairs/lifts, labs) connected seamlessly to outdoor entrances on the same ENU coordinate frame."
        if indoor
        else "- Focus on outdoor/semi-outdoor campus roads, plazas, entrances, walkways, and building footprints."
    )
    return (
        _common_header(site_name, focus, video_path, out_dir, blender_bin, amap_meta_summary, is_360=is_360)
        + f"""
### ROUND 1 OBJECTIVE: Exact Spatial & Geographic Consistency (空间与地理一致性)
Your ONLY priority in Round 1 is **navigation-grade 1:1 spatial & geographic accuracy**. Do NOT waste time on photorealistic shaders or fine decorative props yet.

1. **Amap GCJ-02 Alignment (+X East, +Y North, +Z Up, 1 unit = 1 m)**:
   - Calibrate exact building footprints, road geometry, courtyards, gates, plazas, and North-up orientation directly against `./amap_ref/` (use `amap_satellite_labeled_z18.png` / `amap_vector_z18.png` and `z19` only if valid imagery is present).
   - Trace the exact walkthrough route from `{video_path}` into `campus_manifest.json`.
   {indoor_clause}
2. **Blender Scene & Automated Navigation Validation (`./reconstruct_scene.py`)**:
   - Build clean modular blockout geometry for all buildings, terrain, roads, curbs, stairs, ramps, planters, and navigable corridors.
   - Implement an internal Blender BVH clearance probe along every navigation graph edge (downward ground ray + Go2 robot body clearance check) and assert **0 clearance failures** before saving outputs.
   - Export:
     * `campus_manifest.json` (schema with GCJ-02 calibration, ENU<->pixel transform, building footprints, cameras, waypoints_m, edges, walkthrough, planned_path)
     * `scene.blend` & `scene.glb`
     * `render_ortho_amap.png` (strict North-up orthographic top-down render matching the Amap reference crop!)
     * `render_aerial.png` (3/4 campus overview)
3. **MANDATORY SUBAGENT REVIEW (Round 1)**:
   - Spawn an independent reviewer subagent to compare `render_ortho_amap.png` directly against `./amap_ref/amap_satellite_labeled_z18.png` & `amap_vector_z18.png` and audit the navigation graph clearances.
   - Write critique and implemented fixes to `./review_round_1.md`.
   - Fix EVERY geographic, footprint, orientation, or clearance defect found, re-run Blender, and verify `scene.blend` + `scene.glb` reimport cleanly.

Once Round 1 passes, `campus_manifest.json` (coordinates, building footprints, and navigation graph) will be **FROZEN** by the harness.
"""
    )


def build_round2_geometry_prompt(
    site_name: str,
    focus: str,
    video_path: Path,
    out_dir: Path,
    blender_bin: str,
    amap_meta_summary: str,
    indoor: bool,
    manifest_sha256: str,
    is_360: bool = False,
) -> str:
    indoor_clause = (
        """- **High-Precision Indoor Fidelity**: Extract dense 2–3s frames from indoor segments of the original `.mp4` into `./work/indoor_frames/`. Model detailed interior rooms, workstation arrays/desks/chairs/equipment, glass partitions, corridor doors/fire cabinets/elevator surrounds, helical/straight staircases with individual treads & glass balustrades, reception desks, and real signage/logos seen in the video.
- Keep indoor meshes cleanly organized in separate named Blender objects/collections (`L01 ...`, `L03 ...`, `Atrium ...`) for web cutaway viewers."""
        if indoor
        else "- Focus fine geometry on outdoor facades, canopies, portals, curbs, steps, railings, bollards, signage, street furniture, and vegetation."
    )
    return (
        _common_header(site_name, focus, video_path, out_dir, blender_bin, amap_meta_summary, is_360=is_360)
        + f"""
### ROUND 2 OBJECTIVE: Object Geometry & Fine Visual Fidelity (物体几何与细粒度外观一致性)
Round 1 spatial alignment is **FROZEN** (`campus_manifest.json` SHA-256 baseline: `{manifest_sha256[:16]}...`).

1. **Strict Freeze Contract**:
   - Preserve the exact Amap GCJ-02 calibration, building footprints, and navigation graph waypoints/edges from Round 1.
   - All existing navigation clearance probes MUST continue to pass with **0 flags** after adding all detailed geometry!
2. **Video-Faithful Architectural & Object Geometry**:
   - Inspect `{video_path}` directly to faithfully model real architectural elements: recessed window mullions, vertical cladding bands, entrance canopies, dark granite portals, steps & ramps, bollards, black/yellow curbs, signage/lettering, parked vehicles, planters, and trees/canopies.
   {indoor_clause}
   - Modularize heavy geometry into helper modules (`scene_interior.py`, `scene_lab.py`, etc.) imported by `reconstruct_scene.py`.
3. **Comparison Renders & MANDATORY SUBAGENT REVIEW (Round 2)**:
   - Render key street-level & landmark views matching real video timestamps (`render_entrance.png`, `render_go2_pov.png`, `render_aerial.png`, plus indoor views if applicable) and build side-by-side `./geometry_comparison.png` (real video frames vs matching Blender renders).
   - Spawn an independent reviewer subagent to audit `./geometry_comparison.png` against the original video for missing landmarks, wrong proportions, floating geometry, or blocked walkways.
   - Save findings & fixes to `./review_round_2.md`, fix EVERY defect, re-run Blender, and verify `.blend` & `.glb` reimport cleanly with 0 clearance flags.
"""
    )


def build_round3_shading_prompt(
    site_name: str,
    focus: str,
    video_path: Path,
    out_dir: Path,
    blender_bin: str,
    amap_meta_summary: str,
    manifest_sha256: str,
    prev_render_hashes: Optional[dict] = None,
    is_360: bool = False,
) -> str:
    return (
        _common_header(site_name, focus, video_path, out_dir, blender_bin, amap_meta_summary, is_360=is_360)
        + f"""
### ROUND 3 OBJECTIVE: Photorealistic Lighting & Natural Surface Textures (物理光影与自然材质)
Both spatial alignment AND object geometry from Rounds 1–2 are **FROZEN** (`campus_manifest.json` SHA-256: `{manifest_sha256}`).

1. **Strict Zero-Geometry-Regression Contract**:
   - Do **NOT** alter `campus_manifest.json`, building footprints, navigation waypoints/edges, or mesh topology/triangle positions.
   - Isolate lighting and procedural materials in dedicated modules (`scene_shading.py` + `scene_gltf_maps.py`).
2. **Photorealistic Daylight, Shadows & Color Management (Cycles + AgX + OIDN)**:
   - Match the real outdoor/indoor daylight atmosphere seen in `{video_path}`: physically based Sky/Sun lighting, crisp directional architectural & dappled tree shadows, AgX color management, OpenImageDenoise, realistic Fresnel sky reflections on glass curtain walls, and warm interior lobby/atrium glow visible behind glass.
3. **Natural Procedural Ground & Surface Textures (Eliminate Flat CG Slabs)**:
   - Granite plazas & walkways: multi-scale per-tile tonal variation, fine mineral speckle, recessed grout joints, subtle roughness & AO edge weathering.
   - Asphalt roads & weathered painted curbs: coarse aggregate bump, mottling, chipped curb paint.
   - Brick paths, stepping stones, lawns & foliage: variegated herringbone/brick pavers, mottled subtropical grass, softer multi-tone leafy foliage shading.
   - Bake repeating procedural ground/interior diffuse + normal maps into `scene.glb` (via `scene_gltf_maps.py`) so Three.js WebGL viewers also look crisp without Cycles!
4. **Material Study & MANDATORY SUBAGENT REVIEW (Round 3)**:
   - Regenerate all renders + `./calibration_comparison.png` + a ground material close-up comparison sheet `./review_surfaces.png` (real video ground frames vs Cycles renders).
   - Spawn an independent reviewer subagent to critically audit shadow realism, glass reflections, ground texture naturalness, and verify zero geometric regression.
   - Save findings & fixes to `./review_round_3.md`, refine any remaining flat/CG artifacts, re-run Blender, and verify `campus_manifest.json` SHA-256 is unchanged and all clearance probes pass with 0 flags.
"""
    )
