import json
import struct

import numpy as np
from scipy.spatial import cKDTree

from data import inside, obs

G, Y, R, B, U, C = [
    (19, 164, 126),
    (242, 169, 44),
    (220, 68, 59),
    (55, 118, 216),
    (168, 180, 191),
    (157, 77, 196),
]


def colors(v, z=False):
    a = np.empty((len(v), 3), "u1")
    a[:] = G
    if z:
        a[v < -0.05] = B
        a[v > 0.05] = R
    else:
        a[v >= 0.1] = Y
        a[v > 0.2] = R
    a[~np.isfinite(v)] = U
    return a


def cut(mesh, roi):
    ok = inside(mesh, roi).all(1)
    chunks = []
    src = []
    for i in np.flatnonzero(~ok):
        poly = list(mesh[i])
        for j, h in enumerate(roi):
            if not poly:
                break
            k = j % 3
            sign = 1 if j < 3 else -1
            cp = []
            for a, b in zip(poly, [*poly[1:], poly[0]]):
                sa = (a[k] - h) * sign >= 0
                sb = (b[k] - h) * sign >= 0
                if sa:
                    cp.append(a)
                if sa != sb:
                    cp.append(a + (b - a) * ((h - a[k]) / (b[k] - a[k])))
            poly = cp
        for j in range(1, len(poly) - 1):
            chunks.append([poly[0], poly[j], poly[j + 1]])
            src.append(i)
    return np.concatenate([mesh[ok], np.array(chunks).reshape(-1, 3, 3)]), np.r_[
        np.flatnonzero(ok), np.array(src, int)
    ]


def split(mesh, ids, step):
    pieces = []
    indexes = []
    for _ in range(32):
        lengths = ((mesh - np.roll(mesh, -1, axis=1)) ** 2).sum(2)
        area2 = np.linalg.norm(np.cross(mesh[:, 1] - mesh[:, 0], mesh[:, 2] - mesh[:, 0]), axis=1)
        done = (lengths.max(1) <= step**2) | ((area2 < 0.006) & (lengths.max(1) < 0.81))
        if sum(map(len, pieces)) + len(mesh) > 260000:
            done[:] = True
        pieces.append(mesh[done])
        indexes.append(ids[done])
        if done.all():
            break
        f = mesh[~done]
        k = lengths[~done].argmax(1)
        a, b, c = f[np.arange(len(k))[:, None], (k[:, None] + [0, 1, 2]) % 3].transpose(1, 0, 2)
        v = (a + b) * 0.5
        mesh = np.concatenate([np.stack([a, v, c], 1), np.stack([v, b, c], 1)])
        ids = np.tile(ids[~done], 2)
    return np.concatenate(pieces), np.concatenate(indexes)


def heat_mesh(mesh, out, roi):
    tri, gi, groups = mesh
    clipped, ids = cut(tri, roi)
    verts, ix = split(clipped, ids, 0.165)
    points = verts.reshape(-1, 3)
    tint = np.empty((len(points), 3), "u1")
    tint[:] = U
    # Color only from the same CAD object and a similar normal, never across opposite wall skins.
    node = np.array([g["id"] for g in groups])[gi]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    axis = np.argmax(abs(n), axis=1)
    tag = node * 6 + 2 * axis + (n[np.arange(len(axis)), axis] < 0)
    target = np.repeat(tag[ix], 3)
    sample = tag[out["face"]]
    palette = colors(out["rev"])
    palette[out["conflict"]] = C
    for v in np.unique(target):
        a = np.flatnonzero(target == v)
        b = np.flatnonzero(sample == v)
        if not len(b):
            continue
        d, j = cKDTree(out["a"][b]).query(points[a])
        valid = d <= 0.092
        tint[a[valid]] = palette[b[j[valid]]]
    return points, tint


def glb(path, points, tint, T):
    # Positions use the same ENU origin as the input, expressed in glTF Y-up space.
    verts = obs.apply(points, T)[:, [0, 2, 1]] * [1, 1, -1]
    positions = verts.astype("<f4").tobytes()
    rgb = tint / 255.0
    rgb = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    col = np.c_[rgb, np.ones(len(rgb))]
    data = positions + np.rint(col * 255).astype("u1").tobytes()
    desc = {
        "asset": {"version": "2.0", "generator": "TwinBridge Metric Gate"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "Measured coverage - inspection only"}],
        "buffers": [{"byteLength": len(data)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(positions), "target": 34962},
            {
                "buffer": 0,
                "byteOffset": len(positions),
                "byteLength": len(data) - len(positions),
                "target": 34962,
            },
        ],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,
                "count": len(verts),
                "type": "VEC3",
                "min": verts.min(0).tolist(),
                "max": verts.max(0).tolist(),
            },
            {
                "bufferView": 1,
                "componentType": 5121,
                "count": len(verts),
                "type": "VEC4",
                "normalized": True,
            },
        ],
        "materials": [{"doubleSided": True, "extensions": {"KHR_materials_unlit": {}}}],
        "extensionsUsed": ["KHR_materials_unlit"],
        "meshes": [
            {"primitives": [{"attributes": {"POSITION": 0, "COLOR_0": 1}, "material": 0, "mode": 4}]}
        ],
    }
    s = json.dumps(desc, separators=(",", ":")).encode()
    s += b" " * (-len(s) % 4)
    path.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, len(s) + len(data) + 28, len(s), b"JSON")
        + s
        + struct.pack("<I4s", len(data), b"BIN\0")
        + data
    )
