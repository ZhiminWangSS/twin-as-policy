"""Metric, axis-aligned indoor reconstruction. All coordinates are Z-up metres."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

import numpy as np
from scipy import ndimage

BLENDER = shutil.which("blender") or "/opt/homebrew/bin/blender"


def load_scan(path):
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".npy":
        points = np.load(path)
    elif ext in (".ply", ".pcd"):
        with path.open("rb") as f:
            points = _read_cloud(f, ext)
    else:
        raise ValueError("Expected .ply, .pcd or .npy")
    if points.ndim != 2 or points.shape[1] != 3:
        raise ValueError("Expected N x 3 coordinates")
    points = points[np.isfinite(points).all(axis=1)]
    if not len(points):
        raise ValueError("Empty point cloud")
    return points.astype(float)


def _read_cloud(f, ext):
    fields = []
    if ext == ".ply":
        types = dict(char='i1', uchar='u1', short='i2', ushort='u2', int='i4',
                     uint='u4', float='f4', double='f8', float32='f4', float64='f8')
        vertex = False
        for line in f:
            words = line.decode().split()
            if not words:
                continue
            if words[0] == 'format':
                fmt = words[1]
            elif words[0] == 'element':
                vertex = words[1] == 'vertex'
                if vertex:
                    n = int(words[2])
            elif vertex and words[0] == 'property':
                fields.append((words[2], '<' + types[words[1]]))
            elif words[0] == 'end_header':
                break
        if fmt not in ('ascii', 'binary_little_endian'):
            raise ValueError(fmt)
    else:
        header = {}
        for line in f:
            words = line.decode().split()
            if words:
                header[words[0].upper()] = words[1:]
                if words[0].upper() == 'DATA':
                    break
        fmt = header['DATA'][0].lower()
        if fmt not in ('ascii', 'binary'):
            raise ValueError(fmt)
        n = (int(header['POINTS'][0]) if 'POINTS' in header else
             int(header['WIDTH'][0]) * int(header.get('HEIGHT', ['1'])[0]))
        for i, name in enumerate(header['FIELDS']):
            count = int(header['COUNT'][i]) if 'COUNT' in header else 1
            dtype = '<' + header['TYPE'][i].lower() + header['SIZE'][i]
            for j in range(count):
                fields.append((name if j == 0 else f'{name}_{j}', dtype))
    if fmt == 'ascii':
        columns = [name for name, _ in fields]
        return np.loadtxt(f, usecols=[columns.index(k) for k in 'xyz'], max_rows=n, ndmin=2)
    data = np.fromfile(f, dtype=fields, count=n)
    if len(data) != n:
        raise ValueError("Truncated scan")
    return np.column_stack([data[k] for k in 'xyz'])


def make_demo_scan(out_ply):
    rng = np.random.default_rng(42)
    parts = []

    def plane(origin, extent):
        n = int(np.prod([d for d in extent if d]) * 650)
        parts.append(origin + rng.random((n, 3)) * extent)

    for z in (0, 3):
        plane([0, 0, z], [8, 6, 0])
    for y in (0, 6):
        plane([0, y, 0], [8, 0, 3])
    plane([0, 0, 0], [0, 6, 3])
    plane([8, 0, 0], [0, 2.3, 3])
    plane([8, 3.7, 0], [0, 2.3, 3])
    plane([8, 2.3, 2.1], [0, 1.4, .9])
    for x, y, w, d, h in [(1.2, 1, 1.6, .8, .76), (5, 4, 1.2, .6, 1.9)]:
        plane([x, y, h], [w, d, 0])
        for a in (x, x+w):
            plane([a, y, 0], [0, d, h])
        for b in (y, y+d):
            plane([x, b, 0], [w, 0, h])
    points = np.vstack(parts)
    points += rng.normal(0, .01, points.shape)
    with Path(out_ply).open('wb') as f:
        f.write(f"ply\nformat binary_little_endian 1.0\nelement vertex {len(points)}\n"
                "property float x\nproperty float y\nproperty float z\nend_header\n".encode())
        points.astype('<f4').tofile(f)
    return points


def _plane(values, upper=False):
    edge = np.percentile(values, 99 if upper else 1)
    band = values[np.abs(values-edge) < .09]
    return float(np.median(band)), len(band)


def _proxies(points, floor):
    if not len(points):
        return []
    grid = np.floor((points[:, :2] - points[:, :2].min(0)) / .1).astype(int)
    mask = np.zeros(grid.max(0)+1, bool)
    mask[tuple(grid.T)] = True
    labels, count = ndimage.label(mask, np.ones((3, 3)))
    membership = labels[tuple(grid.T)]
    boxes = []
    for i in range(1, count+1):
        group = points[membership == i]
        if len(group) < 30:
            continue
        lo, hi = np.percentile(group, [1, 99], axis=0)
        if lo[2] < floor+.25:
            lo[2] = floor
        if min(hi-lo) < .1:
            continue
        boxes.append(dict(id=f"Proxy_Obj_{len(boxes)+1:02}", center=((lo+hi)/2).tolist(),
                          size=(hi-lo).tolist(), z_range=[lo[2], hi[2]], point_count=len(group)))
    return boxes


def extract_whitebox_spec(points, voxel_m=.05):
    if voxel_m <= 0:
        raise ValueError("voxel_m must be positive")
    cells, inverse = np.unique(np.floor(points/voxel_m), axis=0, return_inverse=True)
    p = np.empty_like(cells, dtype=float)
    inverse = inverse.ravel()
    for i in range(3):
        p[:, i] = np.bincount(inverse, points[:, i]) / np.bincount(inverse)
    floor, _ = _plane(p[:, 2])
    ceiling, support = _plane(p[:, 2], True)
    if support < .05*len(p) or ceiling-floor < 1.8:
        ceiling = floor+3
    mid = p[(p[:, 2] > floor+.35) & (p[:, 2] < ceiling-.35)]
    if not len(mid):
        raise ValueError("No mid-height wall observations")
    bounds = [_plane(mid[:, i], high)[0] for i in (0, 1) for high in (False, True)]
    walls, openings = [], []
    for axis in (0, 1):
        along = 1-axis
        low, high = bounds[2*along:2*along+2]
        for fixed in bounds[2*axis:2*axis+2]:
            strip = mid[np.abs(mid[:, axis]-fixed) < .075]
            # Use the lower wall band so lintels don't fill doors.
            pos = np.sort(strip[strip[:, 2] < floor+1.8, along])
            pos = np.clip(pos, low, high)
            if len(pos) < 2:
                continue

            def span(a, b):
                return dict(start=[fixed, a] if axis == 0 else [a, fixed],
                            end=[fixed, b] if axis == 0 else [b, fixed])

            start = low
            for j in np.flatnonzero(np.diff(pos) >= .75):
                a, b = pos[j:j+2]
                if a-start > .08:
                    walls.append(span(start, a))
                lintel = strip[(strip[:, along] > a+.06) & (strip[:, along] < b-.06), 2]
                height = float(np.percentile(lintel, 1)-floor) if len(lintel) else ceiling-floor
                openings.append(dict(**span(a, b), width=b-a, height=height))
                start = b
            if high-start > .08:
                walls.append(span(start, high))
    x, y, z = p.T
    a, b, c, d = bounds
    inside = ((x > a+.12) & (x < b-.12) & (y > c+.12) & (y < d-.12)
              & (z > floor+.15) & (z < ceiling-.35))
    return dict(bounds_m=bounds, floor_z=floor, ceiling_z=ceiling, walls=walls,
                openings=openings, proxies=_proxies(p[inside], floor),
                cameras=dict(persp=[a+.35, c+.35, floor+1.55],
                             topdown=[(a+b)/2, (c+d)/2, ceiling+max(b-a, d-c)]))


def write_whitebox_builder(spec, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out/'whitebox_spec.json').write_text(json.dumps(spec, indent=2, allow_nan=False))
    script = out/'whitebox_builder.py'
    shutil.copyfile(Path(__file__).with_name('builder.py.txt'), script)
    return script


def run_blender(blender, script, *args):
    script = Path(script).resolve()
    result = subprocess.run([str(blender), '--factory-startup', '-b', '--python-exit-code', '1',
                             '--python', str(script), '--', *args], cwd=script.parent,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if result.returncode:
        raise ValueError(f'Blender failed on {script.name}:\n{result.stdout[-3000:]}')


def split_walls(walls, openings):
    """Accept both full wall lines and pre-split skeleton segments."""
    pieces = []
    for wall in walls:
        start, end = wall['start'], wall['end']
        axis = 0 if start[0] != end[0] else 1
        fixed = 1-axis
        if start[fixed] != end[fixed]:
            raise ValueError('Skeleton walls must be axis-aligned')
        low, high = sorted((start[axis], end[axis]))
        cuts = []
        for door in openings:
            u, v = door['start'], door['end']
            if u[fixed] == v[fixed] == start[fixed]:
                cuts.append(sorted((u[axis], v[axis])))
        for left, right in sorted(cuts)+[(high, high)]:
            if low < min(left, high):
                a, b = list(start), list(end)
                a[axis], b[axis] = low, min(left, high)
                pieces.append(dict(wall, start=a, end=b))
            low = max(low, right)
    return pieces


def prepare(out, scan=None, demo=False, skeleton=None, blender=BLENDER, render=False):
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if demo:
        scan = out/'demo.ply'
        make_demo_scan(scan)
    if skeleton:
        spec = json.loads(Path(skeleton).read_text())
        spec.setdefault('proxies', [])
        spec.setdefault('openings', [])
        spec.setdefault('cameras', {})
        for door in spec['openings']:
            door.setdefault('height', 2.1)
        spec['walls'] = split_walls(spec['walls'], spec['openings'])
        if 'bounds_m' not in spec:
            xy = np.array([w[k] for w in spec['walls'] for k in ('start', 'end')])
            spec['bounds_m'] = [xy[:, i].min().item() if not high else xy[:, i].max().item()
                                for i in (0, 1) for high in (False, True)]
    else:
        spec = extract_whitebox_spec(load_scan(scan))
    script = write_whitebox_builder(spec, out)
    if render:
        run_blender(blender, script, '--out-dir', str(out))
    return spec, scan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--scan', type=Path)
    source.add_argument('--skeleton', type=Path)
    source.add_argument('--demo', action='store_true')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--run-blender', dest='render', action='store_true')
    parser.add_argument('--blender', default=BLENDER)
    prepare(**vars(parser.parse_args()))


if __name__ == '__main__':
    main()
