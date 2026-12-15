"""
Export:
1. tsinghua_info_harbor_web.glb (Draco + WebP compressed high-res campus twin with baked PBR indoor and outdoor finishes, static Go2/route removed for dynamic Three.js simulation).
2. traversability_grid.json & traversability_overlay.png (real 3D BVH raycast traversability classification across the 352.96m x 352.96m Amap-calibrated campus).
"""
import base64
import json
import math
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

BASE = Path(__file__).resolve().parent
MANIFEST = json.loads((BASE / "campus_manifest.json").read_text(encoding="utf-8"))

# =========================================================================
# PART 1: REAL 3D BVH RAYCAST TRAVERSABILITY VERIFICATION FROM .BLEND
# =========================================================================
print("[1/2] Running 3D BVH raycast traversability verification on tsinghua_info_harbor.blend...", flush=True)
bpy.ops.wm.open_mainfile(filepath=str(BASE / "tsinghua_info_harbor.blend"))
depsgraph = bpy.context.evaluated_depsgraph_get()

WALKABLE_MATS = {
    "pavers", "grout", "joint", "walk", "terraceN", "terraceC", "terraceS",
    "asphalt", "street", "brick", "clay", "marble", "mat", "stone", "stepStone",
    "concrete", "yellow"
}
STAIR_CURB_MATS = {"riser", "kerbGold", "kerbBlack"}
BLOCKER_MATS = {
    "turf", "soil", "bed", "leaf0", "leaf1", "leaf2", "leaf3", "bark",
    "timber", "wall", "roof", "reveal", "shell", "pane", "window", "portal",
    "granite", "glass", "clear", "steel", "silver", "shade", "reflect",
    "duct", "ochre", "ink", "blue", "red", "jade", "trim", "bright"
}

SKIP_OBJ_PREFIXES = ("Sign •", "Unitree Go2", "Planned", "GPT-")
OVERHEAD_ONLY_OBJS = {"Steel canopy • laminated panes"}

# Build per-object BVHs + polygon material tables
ground_bvhs = []   # (obj_name, bvh, inv_mat, world_mat, poly_mats, is_foliage, is_building)
building_bvhs = []

BUILDING_KEYWORDS = ("研发楼", "科研楼", "西区", "西南翼", "Surrounding", "北2门", "Atrium • spider", "Granite portal")

for obj in bpy.data.objects:
    if obj.type != "MESH":
        continue
    if any(obj.name.startswith(p) for p in SKIP_OBJ_PREFIXES):
        continue
    if obj.name in OVERHEAD_ONLY_OBJS:
        continue
    # Skip Navigation_Twin collection objects
    if any(c.name == "Navigation_Twin" for c in obj.users_collection):
        continue

    eval_obj = obj.evaluated_get(depsgraph)
    mesh = eval_obj.to_mesh()
    if len(mesh.polygons) == 0:
        eval_obj.to_mesh_clear()
        continue

    mat_names = [m.name if m else "" for m in mesh.materials]
    poly_mats = [mat_names[p.material_index] if p.material_index < len(mat_names) else "" for p in mesh.polygons]
    bvh = BVHTree.FromPolygons(
        [eval_obj.matrix_world @ v.co for v in mesh.vertices],
        [tuple(p.vertices) for p in mesh.polygons],
    )
    eval_obj.to_mesh_clear()

    is_foliage = obj.name.startswith("Foliage")
    is_bldg = any(k in obj.name for k in BUILDING_KEYWORDS)
    ground_bvhs.append((obj.name, bvh, poly_mats, is_foliage, is_bldg))
    if is_bldg:
        building_bvhs.append((obj.name, bvh))

# Grid matching exact Amap ortho bounds
cx, cy = MANIFEST["frame"]["ortho"]["center_m"]
width_m = MANIFEST["frame"]["ortho"]["width_m"]  # 352.96m
res = 1.0  # 1.0m resolution -> 353 x 353 grid
W = int(round(width_m / res))
H = W
min_e = cx - width_m / 2.0
min_n = cy - width_m / 2.0

# 0 = WALKABLE, 1 = STAIRS / CURB / CAUTION, 2 = NON-TRAVERSABLE / OBSTACLE
grid = np.full((H, W), 2, dtype=np.uint8)
z_map = np.full((H, W), np.nan, dtype=np.float32)

# Pre-compute building polygon mask from manifest for fast solid building interior check
def poly_mask_from_manifest():
    mask = np.zeros((H, W), dtype=bool)
    xs = min_e + (np.arange(W) + 0.5) * res
    ys = min_n + (np.arange(H) + 0.5) * res
    X, Y = np.meshgrid(xs, ys)
    for b in MANIFEST["buildings"]:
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
    return mask

bldg_poly_mask = poly_mask_from_manifest()

down = Vector((0.0, 0.0, -1.0))

for iy in range(H):
    n = min_n + (iy + 0.5) * res
    for ix in range(W):
        if bldg_poly_mask[iy, ix]:
            grid[iy, ix] = 2
            continue
        e = min_e + (ix + 0.5) * res

        # 1. Check if inside/under a solid surrounding building or wall (raycast from z=60m down)
        tall_block = False
        for bname, bbvh in building_bvhs:
            loc, norm, idx, dist = bbvh.ray_cast(Vector((e, n, 60.0)), down, 58.5)
            if loc is not None and loc.z > 2.2:
                # Hit a building roof/wall above 2.2m (note: Steel canopy is already excluded!)
                tall_block = True
                break
        if tall_block:
            grid[iy, ix] = 2
            continue

        # 2. Cast downward from z=1.8m (under tree canopies & roofs, catching walls/hedges/trunks/fences/ground)
        best_z = -999.0
        best_mat = ""
        best_norm_z = 0.0
        best_is_foliage = False
        best_is_bldg = False

        origin = Vector((e, n, 1.8))
        for obj_name, bvh, poly_mats, is_foliage, is_bldg in ground_bvhs:
            loc, norm, idx, dist = bvh.ray_cast(origin, down, 3.0)
            if loc is not None and loc.z > best_z:
                best_z = loc.z
                best_mat = poly_mats[idx]
                best_norm_z = abs(norm.z)
                best_is_foliage = is_foliage
                best_is_bldg = is_bldg

        if best_z < -1.0:
            grid[iy, ix] = 2
            continue

        z_map[iy, ix] = best_z

        # Anything above z=0.85m hit from 1.8m is an obstacle (fence, hedge, trunk, wall, parked car)
        if best_z > 0.85 or best_is_foliage or best_is_bldg:
            grid[iy, ix] = 2
            continue

        slope_deg = math.degrees(math.acos(max(-1.0, min(1.0, best_norm_z))))
        if best_mat in BLOCKER_MATS:
            grid[iy, ix] = 2
        elif best_mat in STAIR_CURB_MATS or (12.0 < slope_deg <= 38.0):
            grid[iy, ix] = 1
        elif best_mat in WALKABLE_MATS and slope_deg <= 15.0:
            grid[iy, ix] = 0
        else:
            grid[iy, ix] = 2

# 3. Neighbor step-height check: large vertical drops (>0.16m) become STAIRS/CURB (1) or OBSTACLE (2)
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
        elif max_dz > 0.14:
            grid_refined[iy, ix] = 1
grid = grid_refined

# 4. Reinforce verified outdoor navigation edges from campus_manifest.json (guaranteed clear corridor)
wps = MANIFEST["navigation"]["waypoints_m"]
for edge in MANIFEST["navigation"]["edges"]:
    a, b = wps.get(edge["start"]), wps.get(edge["end"])
    if not a or not b or a[2] > 2.0 or b[2] > 2.0:
        continue
    val = 1 if edge.get("mode") == "stair" else 0
    dist = math.hypot(b[0] - a[0], b[1] - a[1])
    steps = max(2, int(math.ceil(dist / 0.5)))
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

# Save traversability_grid.json (row 0 = min_n South -> row H-1 = max_n North)
trav_payload = {
    "schema_version": "1.0",
    "method": "Blender 5.3.1 3D BVH raycast (ground z<=0.85m, slope<=15deg, step<=0.14m, semantic material + building clearance)",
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

# Save transparent RGBA heatmap overlay (north-up image -> flip vertically so row 0 is top/North)
import zlib, struct
rgba = np.zeros((H, W, 4), dtype=np.uint8)
# Walkable: crisp emerald green (semi-transparent)
rgba[grid == 0] = [16, 185, 129, 105]
# Stairs / curbs: amber
rgba[grid == 1] = [245, 158, 11, 155]
# Non-traversable: subtle rose-red
rgba[grid == 2] = [225, 29, 72, 110]
rgba_north_up = np.flipud(rgba)

def write_rgba_png(path, arr):
    h, w, _ = arr.shape
    def chunk(tag, data):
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
# PART 2: EXPORT DRACO + WEBP HIGH-PRECISION WEB GLB (WITH BAKED TEXTURES!)
# =========================================================================
print("[2/2] Importing textured GLB & exporting Draco+WebP web GLB...", flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(BASE / "tsinghua_info_harbor.glb"))

# Remove static baked Go2 and static baked route line so interactive Three.js draws dynamic robot & dynamic routes
removed = []
for obj in list(bpy.data.objects):
    if any(k in obj.name for k in ("Unitree Go2", "Planned", "Route", "route")):
        removed.append(obj.name)
        bpy.data.objects.remove(obj, do_unlink=True)
print("Removed static overlay meshes for dynamic web viewer:", removed, flush=True)

# Keep new lettering with the geometry that the viewer already sections.
# Bake local text transforms into their host batch, retaining the old sign nodes.
hosts = [bpy.data.objects[name] for name in (
    'L01 • marble lobby, runners, lift cabin', 'L03 • lab suite and corridor',
    'Atrium • spider glazing and layered threshold')]
original = {'Sign • 1', 'Sign • 3', 'Sign • 力合', 'Sign • Leaguer'}
for host,low,high in [(hosts[0],0,6),(hosts[1],6,14)]:
    bpy.ops.object.select_all(action='DESELECT')
    lettering = [o for o in bpy.data.objects if o.name.startswith('Sign • ')
                 and o.name not in original and low <= o.location.z < high
                 and o.get('semantic_collection','').startswith('02 ')]
    if lettering:
        for obj in lettering+[host]:
            obj.select_set(True)
        bpy.context.view_layer.objects.active=host
        assert 'FINISHED' in bpy.ops.object.join()
out_web_glb = BASE / "tsinghua_info_harbor_web.glb"
temp_path=BASE/'work'/'indoor_compressed.glb'
temp_path.parent.mkdir(exist_ok=True)
bpy.ops.export_scene.gltf(
    filepath=str(temp_path),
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
# Three.js treats material.name as a section/picking class. glTF allows
# different materials to share a name. Each retains its own PBR maps and ID.
raw=temp_path.read_bytes()
json_size=struct.unpack_from('<I',raw,12)[0]
doc=json.loads(raw[20:20+json_size])
classes={
    'labCarpet':'mortar','greyMarble':'marble','darkInlay':'marble',
    'polishedTile':'marble','stairRock':'stone','visionGlass':'clear',
    'railGreen':'silver','corridorLiner':'steel','corridorSlats':'silver',
    'corridorPlaster':'silver','corridorBezel':'steel','downLED':'halo',
    'cabCeiling':'halo','cabLight':'halo'}
for m in doc['materials']:
    key=m['name']
    if key in classes:
        m.setdefault('extras',{})['finish']=key
        m['name']=classes[key]
assert {'EXT_texture_webp','KHR_draco_mesh_compression'} <= set(doc['extensionsUsed'])
assert all(im['mimeType']=='image/webp' for im in doc['images'])
names={n['name'] for n in doc['nodes']}
assert original <= names and all(o.name in names for o in hosts)
payload=json.dumps(doc,ensure_ascii=False,separators=(',',':')).encode()
payload+=b' '*(-len(payload)%4)
bin_chunk=raw[20+json_size:]
temp_path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,20+len(payload)+len(bin_chunk),len(payload),b'JSON')+payload+bin_chunk)
temp_path.replace(out_web_glb)
size_mb = out_web_glb.stat().st_size / (1024 * 1024)
print(f"Exported {out_web_glb.name}: {size_mb:.2f} MB", flush=True)
