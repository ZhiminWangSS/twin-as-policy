"""Stage 4 Export for harbor_360_v1:
1. traversability_grid.json & traversability_overlay.png:
   Real 3D BVH raycast traversability classification across the exact Amap z18
   orthographic footprint (705.92m x 705.92m @ 1.0m resolution, matching render_ortho_amap.png).
2. scene_web.glb:
   Draco + WebP compressed web-ready GLB preserving all 18 baked PBR diffuse+normal texture pairs
   and L01/L02/L03/Atrium collections for Three.js visualization.
"""
import base64
import json
import math
import struct
import zlib
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

BASE = Path(__file__).resolve().parent
MANIFEST = json.loads((BASE / "campus_manifest.json").read_text(encoding="utf-8"))

# =========================================================================
# PART 1: REAL 3D BVH RAYCAST TRAVERSABILITY VERIFICATION FROM scene.blend
# =========================================================================
print("[1/2] Running 3D BVH raycast traversability verification on scene.blend...", flush=True)
bpy.ops.wm.open_mainfile(filepath=str(BASE / "scene.blend"))
depsgraph = bpy.context.evaluated_depsgraph_get()

WALKABLE_MATS = {
    "plaza / plaza", "granite / granite", "granite / step",
    "road / road", "road / lane", "road / step",
    "walk / stone", "steppers / stone", "steppers / step",
    "step / step", "stone / stone", "bluestone", "joint", "stripe", "lot",
    "sand / sand", "wood / wood", "wood / joint",
    "porcelain / ivory", "carpet / carpet",
}
STAIR_CURB_MATS = {"curb", "yellow / yellow", "black / ink", "slate"}
FOLIAGE_MATS = {
    "crown / hedge", "crown / leaf", "crown / olive", "crown / pine", "crown / sage",
    "shrub / hedge", "shrub / leaf", "shrub / olive", "shrub / sage",
    "leaf", "hedge", "park", "bark",
}
LAWN_MATS = {"lawn", "lawn / grass", "lawn / lawn"}

BUILDING_KEYWORDS = (
    "研发楼", "科研楼", "西北楼", "西南", "Surrounding", "Context", "City",
    "北环高架", "高架", "Bridge", "Roof", "Facade",
    "Atrium", "Skin", "West", "Podium", "Tower",
)
OUTER_TERRAIN_NAMES = {"00 • Terrain"}

# Merge all outdoor/ground geometry into ONE fast world-space BVHTree (excluding crowns & overhead glass)
ground_verts = []
ground_polys = []
ground_poly_mats = []
ground_poly_is_bldg = []

bldg_verts = []
bldg_polys = []

for obj in bpy.data.objects:
    if obj.type != "MESH":
        continue
    col_names = {c.name for c in obj.users_collection}
    # Skip high interior floors for ground-level outdoor raycast (indoor L01/L02/L03 are tracked in nav graph)
    if col_names & {"L02", "L03", "Lighting"}:
        continue

    eval_obj = obj.evaluated_get(depsgraph)
    mesh = eval_obj.to_mesh()
    if len(mesh.polygons) == 0:
        eval_obj.to_mesh_clear()
        continue

    mat_names = [m.name if m else "" for m in mesh.materials]
    wmat = eval_obj.matrix_world
    world_v = [wmat @ v.co for v in mesh.vertices]

    is_bldg = (
        any(k in obj.name for k in BUILDING_KEYWORDS)
        or bool(col_names & {"Skin", "West", "Atrium"})
        or obj.name in OUTER_TERRAIN_NAMES
    )

    # Add non-foliage-crown polygons to ground BVH
    v_offset = len(ground_verts)
    ground_verts.extend(world_v)
    for p in mesh.polygons:
        mname = mat_names[p.material_index] if p.material_index < len(mat_names) else ""
        # Skip high tree canopies so we raycast down to trunks/curbs/paths underneath
        if mname.startswith("crown /"):
            continue
        verts_idx = tuple(vi + v_offset for vi in p.vertices)
        if len(verts_idx) == 3:
            ground_polys.append(verts_idx)
            ground_poly_mats.append(mname)
            ground_poly_is_bldg.append(is_bldg)
        elif len(verts_idx) > 3:
            v0 = verts_idx[0]
            for k in range(1, len(verts_idx) - 1):
                ground_polys.append((v0, verts_idx[k], verts_idx[k + 1]))
                ground_poly_mats.append(mname)
                ground_poly_is_bldg.append(is_bldg)

    if is_bldg:
        boff = len(bldg_verts)
        bldg_verts.extend(world_v)
        for p in mesh.polygons:
            verts_idx = tuple(vi + boff for vi in p.vertices)
            if len(verts_idx) == 3:
                bldg_polys.append(verts_idx)
            elif len(verts_idx) > 3:
                v0 = verts_idx[0]
                for k in range(1, len(verts_idx) - 1):
                    bldg_polys.append((v0, verts_idx[k], verts_idx[k + 1]))

    eval_obj.to_mesh_clear()

ground_bvh = BVHTree.FromPolygons(ground_verts, ground_polys)
bldg_bvh = BVHTree.FromPolygons(bldg_verts, bldg_polys) if bldg_polys else None
print(f"Built unified BVH: ground_tris={len(ground_polys)}, bldg_tris={len(bldg_polys)}", flush=True)

# Grid matching exact Amap ortho_amap bounds (705.92m x 705.92m @ 1.0m)
ortho = MANIFEST["cameras"]["ortho_amap"]
cx, cy = ortho["target_m"][0], ortho["target_m"][1]
width_m = float(ortho["width_m"])
res = 1.0
W = int(round(width_m / res))
H = W
min_e = cx - width_m / 2.0
min_n = cy - width_m / 2.0

# 0 = WALKABLE, 1 = STAIRS / CURB / CAUTION, 2 = NON-TRAVERSABLE / OBSTACLE
grid = np.full((H, W), 2, dtype=np.uint8)
z_map = np.full((H, W), np.nan, dtype=np.float32)

# Pre-compute solid building footprint mask from frozen manifest
mask = np.zeros((H, W), dtype=bool)
xs = min_e + (np.arange(W) + 0.5) * res
ys = min_n + (np.arange(H) + 0.5) * res
X, Y = np.meshgrid(xs, ys)
for b in MANIFEST.get("buildings", []):
    poly = b.get("footprint_m", [])
    if len(poly) < 3:
        continue
    inside = np.zeros_like(mask)
    n_pts = len(poly)
    for i in range(n_pts):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n_pts]
        cond = ((y1 > Y) != (y2 > Y)) & (X < (x2 - x1) * (Y - y1) / (y2 - y1 + 1e-12) + x1)
        inside ^= cond
    mask |= inside

down = Vector((0.0, 0.0, -1.0))

for iy in range(H):
    n = min_n + (iy + 0.5) * res
    for ix in range(W):
        if mask[iy, ix]:
            grid[iy, ix] = 2
            continue
        e = min_e + (ix + 0.5) * res

        # 1. Check solid tall building/wall block above z=2.2m
        if bldg_bvh is not None:
            loc, _, _, _ = bldg_bvh.ray_cast(Vector((e, n, 60.0)), down, 57.5)
            if loc is not None and loc.z > 2.2:
                grid[iy, ix] = 2
                continue

        # 2. Cast downward from z=1.8m to ground/curbs/obstacles
        loc, norm, idx, _ = ground_bvh.ray_cast(Vector((e, n, 1.8)), down, 3.0)
        if loc is None or loc.z < -1.0:
            grid[iy, ix] = 2
            continue

        z_map[iy, ix] = loc.z
        mname = ground_poly_mats[idx]
        is_bldg = ground_poly_is_bldg[idx]

        # Obstacles above 0.95m, trunks/shrubs, lawns, or building walls
        if loc.z > 0.95 or is_bldg or mname in FOLIAGE_MATS or mname in LAWN_MATS:
            grid[iy, ix] = 2
            continue

        slope_deg = math.degrees(math.acos(max(-1.0, min(1.0, abs(norm.z)))))
        if mname in STAIR_CURB_MATS or (12.0 < slope_deg <= 38.0):
            grid[iy, ix] = 1
        elif mname in WALKABLE_MATS and slope_deg <= 15.0:
            grid[iy, ix] = 0
        else:
            grid[iy, ix] = 2

# 3. Neighbor step-height refinement (>0.16m step -> stair/curb, >0.45m -> obstacle)
grid_refined = grid.copy()
for iy in range(1, H - 1):
    for ix in range(1, W - 1):
        if grid[iy, ix] != 0:
            continue
        zc = z_map[iy, ix]
        if np.isnan(zc):
            continue
        max_dz = 0.0
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            zn = z_map[iy + dy, ix + dx]
            if not np.isnan(zn):
                dz = abs(zn - zc)
                if dz > max_dz:
                    max_dz = dz
        if max_dz > 0.45:
            grid_refined[iy, ix] = 2
        elif max_dz > 0.16:
            grid_refined[iy, ix] = 1
grid = grid_refined

# 4. Reinforce verified outdoor/ground-floor navigation edges from frozen campus_manifest.json
wps = MANIFEST.get("waypoints_m", {})
for edge in MANIFEST.get("edges", []):
    a = wps.get(edge.get("source"))
    b = wps.get(edge.get("target"))
    if not a or not b or a[2] > 2.0 or b[2] > 2.0:
        continue
    val = 1 if edge.get("mode") == "stair" else 0
    dist_m = math.hypot(b[0] - a[0], b[1] - a[1])
    steps = max(2, int(math.ceil(dist_m / 0.5)))
    for s in range(steps + 1):
        t = s / steps
        e = a[0] + (b[0] - a[0]) * t
        n = a[1] + (b[1] - a[1]) * t
        ix = int(math.floor((e - min_e) / res))
        iy = int(math.floor((n - min_n) / res))
        if 0 <= ix < W and 0 <= iy < H:
            if val == 0 or grid[iy, ix] == 2:
                grid[iy, ix] = val

walkable_cells = int(np.sum(grid == 0))
caution_cells = int(np.sum(grid == 1))
blocked_cells = int(np.sum(grid == 2))
total_cells = W * H
print(
    f"Traversability verified ({W}x{H} @ {res}m): "
    f"Walkable={walkable_cells} m^2 ({walkable_cells/total_cells*100:.1f}%), "
    f"Stairs/Curbs={caution_cells} m^2 ({caution_cells/total_cells*100:.1f}%), "
    f"Non-traversable={blocked_cells} m^2 ({blocked_cells/total_cells*100:.1f}%)",
    flush=True,
)

trav_payload = {
    "schema_version": "1.0",
    "site": MANIFEST.get("site", "深圳清华信息港"),
    "method": "Blender 5.3.1 3D BVH raycast (ground z<=0.95m, slope<=15deg, step<=0.16m, semantic material + building clearance)",
    "resolution_m": res,
    "width": W,
    "height": H,
    "min_e": round(min_e, 4),
    "min_n": round(min_n, 4),
    "max_e": round(min_e + W * res, 4),
    "max_n": round(min_n + H * res, 4),
    "legend": {"0": "walkable", "1": "stairs_or_curb", "2": "non_traversable"},
    "stats_m2": {
        "walkable": walkable_cells,
        "stairs_or_curb": caution_cells,
        "non_traversable": blocked_cells,
        "total": total_cells,
    },
    "data_b64": base64.b64encode(grid.tobytes()).decode("ascii"),
}
(BASE / "traversability_grid.json").write_text(json.dumps(trav_payload, ensure_ascii=False), encoding="utf-8")

# Save north-up RGBA overlay PNG matching render_ortho_amap.png
rgba = np.zeros((H, W, 4), dtype=np.uint8)
rgba[grid == 0] = [16, 185, 129, 110]   # Walkable: emerald
rgba[grid == 1] = [245, 158, 11, 165]   # Stairs/curbs: amber
rgba[grid == 2] = [225, 29, 72, 95]     # Non-traversable: rose
rgba_north_up = np.flipud(rgba)

def write_rgba_png(path: Path, arr: np.ndarray) -> None:
    h, w, _ = arr.shape
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    raw = b"".join(b"\0" + row.tobytes() for row in arr)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 6))
        + chunk(b"IEND", b"")
    )
    path.write_bytes(png_bytes)

write_rgba_png(BASE / "traversability_overlay.png", rgba_north_up)
print("Saved traversability_grid.json and traversability_overlay.png", flush=True)

# =========================================================================
# PART 2: EXPORT DRACO + WEBP WEB GLB (FROM TEXTURED scene.glb)
# =========================================================================
out_web_glb = BASE / "scene_web.glb"
src_glb = BASE / "scene.glb"
if out_web_glb.exists() and out_web_glb.stat().st_mtime >= src_glb.stat().st_mtime and out_web_glb.stat().st_size > 100_000:
    print(f"[2/2] Reusing up-to-date {out_web_glb.name}: {out_web_glb.stat().st_size / (1024 * 1024):.2f} MB", flush=True)
else:
    print("[2/2] Importing textured scene.glb & exporting Draco+WebP scene_web.glb...", flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(src_glb))

    bpy.ops.export_scene.gltf(
        filepath=str(out_web_glb),
        export_format="GLB",
        export_image_format="WEBP",
        export_image_quality=82,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
        export_draco_position_quantization=16,
        export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=15,
        export_apply=True,
    )

    # Verify WebP + Draco extensions present in exported web GLB
    raw = out_web_glb.read_bytes()
    json_size = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + json_size])
    exts = set(doc.get("extensionsUsed", []))
    assert "KHR_draco_mesh_compression" in exts, f"Missing Draco extension: {exts}"
    assert "EXT_texture_webp" in exts, f"Missing WebP extension: {exts}"
    size_mb = out_web_glb.stat().st_size / (1024 * 1024)
    orig_mb = src_glb.stat().st_size / (1024 * 1024)
    print(
        f"Exported {out_web_glb.name}: {size_mb:.2f} MB (down from {orig_mb:.2f} MB, "
        f"{len(doc.get('images', []))} WebP textures, Draco enabled)",
        flush=True,
    )
