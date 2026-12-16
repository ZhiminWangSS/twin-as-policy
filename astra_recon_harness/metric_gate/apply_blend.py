"""Run inside Blender on a copy after strict verification. No Python from the model is loaded."""

import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

patch, target = sys.argv[sys.argv.index("--") + 1 :]
data = json.loads(Path(patch).read_text())
if not data["accepted"] or Path(target).exists():
    raise ValueError("invalid patch or occupied destination")


def bounds(o):
    v = [o.matrix_world @ Vector(p.co) for p in o.data.vertices]
    return [f(p[k] for p in v) for f in (min, max) for k in range(3)]


def verify(o, expected):
    if max(abs(x - y) for x, y in zip(bounds(o), expected)) > 0.015:
        raise ValueError("GLB and Blender geometry disagree: " + o.name)


for change in data["moves"]:
    o = bpy.data.objects[change["name"]]
    if (
        o.type != "MESH"
        or o.children
        or o.constraints
        or o.animation_data
        or o.modifiers
        or o.data.shape_keys
    ):
        raise ValueError("cannot patch constrained assembly")
    verify(o, change["source_bounds_enu_m"])
    M = o.matrix_world.copy()
    M.translation += Vector(change["enu_shift_m"])
    o.matrix_world = M
bpy.context.view_layer.update()
for change in data["moves"]:
    verify(
        bpy.data.objects[change["name"]],
        [a + b for a, b in zip(change["source_bounds_enu_m"], change["enu_shift_m"] * 2)],
    )
bpy.ops.wm.save_as_mainfile(filepath=str(Path(target).resolve()), copy=True, compress=True)
