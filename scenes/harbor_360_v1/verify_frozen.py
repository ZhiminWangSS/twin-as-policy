"""Compare Round 3 geometry against the original Round 2 files, without resaving.
Run /opt/homebrew/bin/blender --factory-startup -b --python-exit-code 1 --python verify_frozen.py
"""
import hashlib
import json
from pathlib import Path
import struct

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "work/r3/baseline"
SHA = {
    "scene.blend": "2575ec4b4ef409195fa93d730beadbbb0a123b3261a1708d17c820d42cd01df1",
    "scene.glb": "f8c48192a9d668476786432b03f03510e4e72adfbb2fe3605a25c942c94b004d",
    "campus_manifest.json": "28e817590f15f7419a1d48ab1a0be4dfb26ed8b7889a1af51abfe301cf288dbb",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(record):
    return sha(json.dumps(record, sort_keys=True).encode())


def values(items, name, n=1, dtype=np.int32):
    data = np.empty(len(items)*n, dtype=dtype)
    items.foreach_get(name, data)
    return data.reshape(len(items), n)


def blend(path):
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
    bpy.context.view_layer.update()
    out = {}
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        m = obj.data
        assert not (obj.modifiers or obj.parent or obj.constraints or m.shape_keys), obj.name
        m.calc_loop_triangles()
        coords = values(m.vertices, "co", 3, np.float32)
        tris = values(m.loop_triangles, "vertices", 3)
        out[obj.name] = dict(
            matrix=sha(np.array(obj.matrix_world, dtype=np.float32).tobytes()),
            positions=sha(coords.tobytes()), edges=sha(values(m.edges, "vertices", 2).tobytes()),
            face_starts=sha(values(m.polygons, "loop_start").tobytes()),
            face_sizes=sha(values(m.polygons, "loop_total").tobytes()),
            corners=sha(values(m.loops, "vertex_index").tobytes()),
            corner_edges=sha(values(m.loops, "edge_index").tobytes()),
            indices=sha(tris.tobytes()), triangle_positions=sha(coords[tris].tobytes()),
            triangles=len(tris), vertices=len(coords))
    return out


def glb(path):
    # Inspect actual binary streams. No welding, reimport rounding, or sorting of triangles.
    data = path.read_bytes()
    magic, version, size, length, chunk = struct.unpack_from("<4sIII4s", data)
    assert (magic, version, size, chunk) == (b"glTF", 2, len(data), b"JSON")
    g = json.loads(data[20:20+length])
    assert data[24+length:28+length] == b"BIN\0"
    raw = memoryview(data)[28+length:]

    def read(index, width):
        acc = g["accessors"][index]
        view = g["bufferViews"][acc["bufferView"]]
        assert not view["buffer"] and "sparse" not in acc
        typ = np.dtype({5126:"<f4", 5123:"<u2", 5125:"<u4", 5121:"u1"}[acc["componentType"]])
        assert (width == 3 and typ == np.float32 and acc["type"] == "VEC3") or (
            width == 1 and typ.kind == "u" and acc["type"] == "SCALAR")
        return np.ndarray((acc["count"], width), dtype=typ, buffer=raw,
                          offset=acc.get("byteOffset", 0) + view.get("byteOffset", 0),
                          strides=(view.get("byteStride", width*typ.itemsize), typ.itemsize))

    out = {}
    roots = g["scenes"][g["scene"]]["nodes"]
    assert not g.get("animations") and not g.get("skins")
    assert not any(n.get("children") for n in g["nodes"])
    for i, node in enumerate(g["nodes"]):
        if "mesh" not in node:
            continue
        assert roots.count(i) == 1 and "extensions" not in node
        name = node["name"]
        assert name not in out
        mesh = g["meshes"][node["mesh"]]
        parts = []
        for p in mesh["primitives"]:
            assert p.get("mode", 4) == 4 and not p.get("targets")
            xyz = read(p["attributes"]["POSITION"], 3)
            idx = read(p["indices"], 1).astype("<u4").reshape(-1, 3)
            parts.append(dict(vertices=len(xyz), triangles=len(idx),
                              positions=sha(xyz.tobytes()), indices=sha(idx.tobytes()),
                              triangle_positions=sha(xyz[idx].tobytes())))
        out[name] = dict(matrix=digest({k:node.get(k) for k in
                                       ("matrix", "translation", "rotation", "scale")}),
                         vertices=sum(p["vertices"] for p in parts),
                         triangles=sum(p["triangles"] for p in parts),
                         **{key:digest([p[key] for p in parts])
                            for key in ("positions", "indices", "triangle_positions")})
    assert len(out) == len(g["meshes"])
    return out


def check():
    assert sha((ROOT / "campus_manifest.json").read_bytes()) == SHA["campus_manifest.json"]
    report = {"round_2_sha256":SHA}
    for filename, inspect in (("scene.blend", blend), ("scene.glb", glb)):
        assert sha((BASE / filename).read_bytes()) == SHA[filename]
        before = inspect(BASE / filename)
        after = inspect(ROOT / filename)
        drift = {}
        for name in sorted(before.keys() | after.keys()):
            if name not in before or name not in after:
                drift[name] = ["object_set"]
            elif before[name] != after[name]:
                drift[name] = [k for k in before[name] if before[name][k] != after[name][k]]
        report[filename] = dict(
            sha256=sha((ROOT / filename).read_bytes()), meshes=len(after),
            vertices=sum(o["vertices"] for o in after.values()),
            triangles=sum(o["triangles"] for o in after.values()),
            reference_geometry=digest(before), current_geometry=digest(after), changed_meshes=drift)
    dest = ROOT / "work/r3/audit_geometry.json"
    dest.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(dest.read_text())
    assert all(not report[name]["changed_meshes"] for name in ("scene.blend", "scene.glb"))


if __name__ == "__main__":
    check()
