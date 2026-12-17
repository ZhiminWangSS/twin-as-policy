"""Generate an offline deterministic acceptance test. No measurements from the real building."""

import json
import struct
import sys
from pathlib import Path

import numpy as np

from data import dump


def fixture(d):
    d = Path(d)
    d.mkdir(exist_ok=True, parents=True)
    rng = np.random.default_rng(184)
    nodes = []
    views = []
    access = []
    meshes = []
    data = bytearray()
    spec = [
        ("floor", 2, 0),
        ("ceiling", 2, 2.7),
        ("west", 0, 0),
        ("east", 0, 5),
        ("south", 1, 0),
        ("north", 1, 4),
    ]
    for name, k, x in spec:
        i = len(nodes)
        a = np.zeros((4, 3))
        a[:, k] = x
        a[:, [j for j in range(3) if j != k]] = np.array([[0, 0], [1, 0], [1, 1], [0, 1]]) * np.delete(
            [5.0, 4.0, 2.7], k
        )
        v = a[[0, 1, 2, 2, 3, 0]][:, [0, 2, 1]] * [1, 1, -1]
        nodes.append({"mesh": i, "name": name, "translation": [0, 0.27 if i == 1 else 0, 0]})
        meshes.append({"primitives": [{"attributes": {"POSITION": i}}]})
        views.append({"buffer": 0, "byteOffset": len(data), "byteLength": v.size * 4})
        access.append(
            {
                "bufferView": i,
                "count": 6,
                "type": "VEC3",
                "componentType": 5126,
                "min": v.min(0).tolist(),
                "max": v.max(0).tolist(),
            }
        )
        data += v.astype("<f4").tobytes()
    j = json.dumps(
        {
            "asset": {"version": "2.0"},
            "scene": 0,
            "scenes": [{"nodes": list(range(6))}],
            "buffers": [{"byteLength": len(data)}],
            "nodes": nodes,
            "meshes": meshes,
            "bufferViews": views,
            "accessors": access,
        }
    ).encode()
    j += b" " * (-len(j) % 4)
    (d / "example.glb").write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, 28 + len(j) + len(data), len(j), b"JSON")
        + j
        + struct.pack("<I4s", len(data), b"BIN\0")
        + data
    )
    cfg = {
        "name": "合成房间 · 已知偏移测试",
        "model": "example.glb",
        "roi": [-0.1, -0.1, -0.1, 5.1, 4.1, 3.1],
        "local_from_scan": np.eye(4),
        "check_points": [p + p for p in [[0, 0, 0], [5, 0, 0], [0, 4, 1], [5, 4, 2]]],
        "editable": ["ceiling"],
        "layer_limits_m": {"overhead": 0.1, "floor": 0.03},
        "critical": [
            {
                "name": "room width",
                "axis": 0,
                "tolerance_m": 0.1,
                "boxes": [[-0.08, 0.1, 0.1, 0.08, 3.9, 2.64], [4.92, 0.1, 0.1, 5.08, 3.9, 2.64]],
            }
        ],
    }
    # Different rays and origins in the two views of a box.
    for key, origin in [("training", [1.15, 1.49, 1.22]), ("holdout", [3.25, 2.76, 1.38])]:
        q = rng.normal(size=(115000, 3))
        r = np.where(q > 0, [5.0, 4.0, 2.7], 0.0)
        points = origin + q * np.min((r - origin) / q, axis=1)[:, None] + rng.normal(0, 0.002, q.shape)
        np.save(d / (key + ".npy"), points)
        cfg[key] = [{"path": key + ".npy", "origin_m": origin, "epoch": "synthetic-only"}]
    dump(d / "config.json", cfg)


if __name__ == "__main__":
    fixture(sys.argv[1])
