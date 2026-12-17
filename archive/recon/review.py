"""One review for mesh fidelity, traversability and visual evidence."""
import argparse
import json
from pathlib import Path
import struct
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
from scipy import ndimage
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

from .whitebox import BLENDER, load_scan, run_blender


def read_glb(path, blender=BLENDER):
    """Return world-space triangles (N,3,3), converting glTF Y-up to Blender Z-up."""
    blob = Path(path).read_bytes()
    if struct.unpack_from('<4sII', blob) != (b'glTF', 2, len(blob)):
        raise ValueError('Invalid GLB 2 header')
    offset = 12
    chunks = {}
    while offset < len(blob):
        length, tag = struct.unpack_from('<I4s', blob, offset)
        offset += 8
        chunks[tag] = memoryview(blob)[offset:offset+length]
        offset += length
    doc = json.loads(bytes(chunks[b'JSON']))
    if 'KHR_draco_mesh_compression' in doc.get('extensionsUsed', []):
        with tempfile.TemporaryDirectory(dir=Path(path).resolve().parent) as folder:
            script = Path(folder)/'decode.py'
            dest = Path(folder)/'plain.glb'
            script.write_text("""import bpy, sys
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[-2])
bpy.ops.export_scene.gltf(filepath=sys.argv[-1], export_format='GLB',
                          export_draco_mesh_compression_enable=False)
""")
            run_blender(blender, script, str(Path(path).resolve()), str(dest))
            return read_glb(dest, blender)

    def array(index):
        acc = doc['accessors'][index]
        view = doc['bufferViews'][acc['bufferView']]
        dtype = np.dtype({5121:'u1', 5123:'<u2', 5125:'<u4', 5126:'<f4'}[acc['componentType']])
        cols = {'SCALAR':1, 'VEC3':3}[acc['type']]
        start = view.get('byteOffset', 0)+acc.get('byteOffset', 0)
        stride = view.get('byteStride', cols*dtype.itemsize)
        return np.ndarray((acc['count'], cols), dtype, chunks[b'BIN\0'], start,
                          strides=(stride, dtype.itemsize))

    result = []

    def visit(index, parent):
        node = doc['nodes'][index]
        if 'matrix' in node:
            local = np.array(node['matrix']).reshape(4, 4).T
        else:
            local = np.eye(4)
            rotation = Rotation.from_quat(node.get('rotation', [0, 0, 0, 1]))
            local[:3, :3] = rotation.as_matrix()*node.get('scale', [1, 1, 1])
            local[:3, 3] = node.get('translation', [0, 0, 0])
        transform = parent @ local
        if 'mesh' in node:
            for prim in doc['meshes'][node['mesh']]['primitives']:
                if prim.get('mode', 4) != 4:
                    continue
                vertices = array(prim['attributes']['POSITION']) @ transform[:3, :3].T + transform[:3, 3]
                if 'indices' in prim:
                    vertices = vertices[array(prim['indices']).ravel()]
                result.append(vertices.reshape(-1, 3, 3))
        for child in node.get('children', []):
            visit(child, transform)

    nodes = doc.get('nodes', [])
    children = {i for n in nodes for i in n.get('children', [])}
    roots = [i for i in range(len(nodes)) if i not in children]
    if doc.get('scenes'):
        roots = doc['scenes'][doc.get('scene', 0)].get('nodes', [])
    for i in roots:
        visit(i, np.eye(4))
    if not result:
        raise ValueError('No triangle primitives in GLB')
    return np.concatenate(result)[:, :, [0, 2, 1]] * [1, -1, 1]


def areas(tri):
    return .5*np.linalg.norm(np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0]), axis=1)


def sample_surface(tri, spacing=.05):
    area = areas(tri)
    if area.sum() <= 0:
        raise ValueError('Degenerate mesh')
    rng = np.random.default_rng(42)
    n = min(3000000, int(np.ceil(area.sum()/spacing**2)))
    chosen = rng.choice(len(tri), n, p=area/area.sum())
    u, v = rng.random((2, n, 1))
    u = np.sqrt(u)
    return ((1-u)*tri[chosen, 0]+u*(1-v)*tri[chosen, 1]+u*v*tri[chosen, 2])


def height_deltas(tri, spec):
    # Prefer the interior faces of the two broadest horizontal slabs.
    flat = tri[np.ptp(tri[:, :, 2], axis=1) < 1e-5]
    levels, inverse = np.unique(flat[:, 0, 2].round(5), return_inverse=True)
    weights = np.bincount(inverse.ravel(), weights=areas(flat))
    mid = (spec['floor_z']+spec['ceiling_z'])/2
    result = {}
    for name, side, pick in [('floor', levels < mid, max), ('ceiling', levels > mid, min)]:
        group = levels[side & (weights >= .95*weights[side].max())] if side.any() else []
        result[name+'_dz_m'] = float(pick(group)-spec[name+'_z']) if len(group) else None
    return result


def lidar_check(points, surface, tri, spec, limit):
    distances = cKDTree(surface).query(points)[0]
    reverse = cKDTree(points).query(surface)[0]
    cells, inverse, counts = np.unique(np.floor(points/.5), axis=0,
                                       return_inverse=True, return_counts=True)
    groups = np.split(distances[np.argsort(inverse.ravel())], counts.cumsum()[:-1])
    worst = [dict(center=((cell+.5)*.5).tolist(), p90_m=float(np.percentile(group, 90)),
                  count=len(group)) for cell, group in zip(cells, groups)]
    worst.sort(key=lambda item: item['p90_m'], reverse=True)
    p90 = float(np.percentile(distances, 90))
    return dict(passed=p90 <= limit, median_m=float(np.median(distances)), p90_m=p90,
                mean_m=float(distances.mean()), p90_limit_m=limit, worst_cells=worst[:5],
                reverse_coverage=float(np.mean(reverse <= .15)), **height_deltas(tri, spec)), distances


def nav_check(surface, spec, radius=.45):
    a, b, c, d = spec['bounds_m']
    step = .1
    shape = np.maximum(1, np.ceil(np.array([b-a, d-c])/step).astype(int))
    z = surface[:, 2]-spec['floor_z']
    obstacles = surface[(z >= .12) & (z <= .85), :2]
    indices = np.floor((obstacles-[a, c])/step).astype(int)
    occupied = np.zeros(shape, bool)
    occupied[tuple(np.clip(indices, 0, shape-1).T)] = True
    free = ndimage.distance_transform_edt(~occupied)*step > radius if occupied.any() else ~occupied
    labels, n = ndimage.label(free)
    reachable = labels == (1+np.bincount(labels.ravel())[1:].argmax()) if n else free
    blocked = []
    for i, opening in enumerate(spec.get('openings', [])):
        start, end = np.array(opening['start']), np.array(opening['end'])
        axis = int(np.argmax(abs(end-start)))
        width = abs(end[axis]-start[axis])
        center = (start+end)/2
        index = np.clip(((center-[a, c])/step).astype(int), 0, shape-1)
        line = np.take(reachable, index[1-axis], axis=1-axis)
        pos = (np.arange(len(line))+.5)*step + [a, c][axis]
        if opening.get('height', 2.1) < .85 or not np.any(line & (abs(pos-center[axis]) <= width/2-radius)):
            blocked.append(i)
    area = float(reachable.sum()*step**2)
    return dict(passed=bool(area and not blocked), walkable_area_m2=area,
                blocked_openings=blocked, radius_m=radius), occupied, reachable


def label(image, xy, text, size=18):
    try:
        font = ImageFont.truetype('DejaVuSans.ttf', size)
    except OSError:
        try:
            font = ImageFont.load_default(size=size)
        except TypeError:
            font = ImageFont.load_default()
    ImageDraw.Draw(image).text(xy, text, fill='#172636', font=font)


def save_map(path, pixels, title, legend):
    image = Image.new('RGB', (960, 780), 'white')
    plot = ImageOps.contain(Image.fromarray(pixels.transpose(1, 0, 2)[::-1]),
                            (900, 620), Image.Resampling.NEAREST)
    image.paste(plot, ((960-plot.width)//2, 75+(620-plot.height)//2))
    label(image, (32, 24), title, 23)
    for i, (color, text) in enumerate(legend):
        x = 32+i*300
        ImageDraw.Draw(image).rectangle((x, 720, x+70, 743), fill=tuple(color))
        label(image, (x+82, 720), text)
    image.save(path)


def residual_map(path, points, distances, report):
    colors = [(28, 164, 113), (249, 194, 48), (222, 60, 62)]
    xy = points[:, :2]-points[:, :2].min(0)
    grid = (xy*(440/max(xy.max(), .01))).astype(int)
    heat = np.zeros(grid.max(0)+1, np.uint8)
    np.maximum.at(heat, tuple(grid.T), np.digitize(distances, [.05, .15])+1)
    pixels = np.array([(242, 245, 248)]+colors, np.uint8)[heat]
    title = f"LiDAR residual    median {report['median_m']:.3f} m    p90 {report['p90_m']:.3f} m"
    save_map(path, pixels, title, zip(colors, ['< 5 cm', '5 - 15 cm', '> 15 cm']))


def visual_sheet(glb, out, refs, heatmap):
    prefix = 'whitebox_' if glb.stem == 'whitebox' else 'render_'
    renders = sorted(glb.parent.glob(prefix+'*.png'))
    frames = sorted(p for p in Path(refs).iterdir() if p.suffix.lower() in
                    ('.jpg', '.jpeg', '.png', '.webp')) if refs else []
    if len(frames) > 8:
        frames = [frames[i] for i in np.linspace(0, len(frames)-1, 8, dtype=int)]
    if heatmap:
        renders.append(heatmap)
    renders.append(out/'nav_clearance_map.png')
    columns = [frames, renders] if frames else [renders[::2], renders[1::2]]
    sheet = Image.new('RGB', (1200, 420*max(map(len, columns))+36), '#f4f6f8')
    label(sheet, (16, 8), 'Walkthrough and reconstruction' if frames else 'Model only / no reference frames')
    for col, paths in enumerate(columns):
        for row, path in enumerate(paths):
            x, y = col*600, row*420+36
            label(sheet, (x+16, y+10), ('Reference / ' if frames and not col else 'Model / ')+path.name)
            with Image.open(path) as image:
                tile = ImageOps.contain(image.convert('RGB'), (576, 366))
                sheet.paste(tile, (x+(600-tile.width)//2, y+42))
    path = out/'visual_review_sheet.png'
    sheet.save(path)
    return str(path)


def review(glb, spec, out, scan=None, ref_frames=None, p90_limit=None, blender=BLENDER):
    glb, out = Path(glb), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if not isinstance(spec, dict):
        spec = json.loads(Path(spec).read_text())
    tri = read_glb(glb, blender)
    surface = sample_surface(tri)
    lidar = heatmap = None
    feedback = []
    if scan:
        limit = p90_limit if p90_limit is not None else (.4 if spec.get('outdoor') else .15)
        points = load_scan(scan)
        lidar, distances = lidar_check(points, surface, tri, spec, limit)
        heatmap = out/'lidar_residual_map.png'
        residual_map(heatmap, points, distances, lidar)
        if not lidar['passed']:
            feedback.append(f"LiDAR p90 {lidar['p90_m']:.3f} m exceeds {limit} m. Inspect worst_cells.")
    nav, occupied, reachable = nav_check(surface, spec)
    pixels = np.full((*occupied.shape, 3), (230, 232, 236), np.uint8)
    pixels[occupied] = (39, 54, 72)
    pixels[reachable] = (28, 164, 113)
    save_map(out/'nav_clearance_map.png', pixels, f"Go2 clearance    {nav['walkable_area_m2']:.2f} m2",
             [((39, 54, 72), 'Obstacle'), ((230, 232, 236), 'Excluded'), ((28, 164, 113), 'Reachable')])
    if not nav['passed']:
        feedback.append(f"Check Go2 paths and blocked opening indices {nav['blocked_openings']}.")
    sheet = visual_sheet(glb, out, ref_frames, heatmap)
    report = dict(passed=not feedback, lidar=lidar, nav=nav, visual_sheet=sheet, feedback=feedback)
    (out/'review_report.json').write_text(json.dumps(report, indent=2))
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('glb', 'spec', 'out', 'scan', 'ref-frames'):
        parser.add_argument('--'+name, type=Path, required=name in ('glb', 'spec', 'out'))
    parser.add_argument('--p90-limit', type=float)
    parser.add_argument('--blender', default=BLENDER)
    print(json.dumps(review(**vars(parser.parse_args())), indent=2))
