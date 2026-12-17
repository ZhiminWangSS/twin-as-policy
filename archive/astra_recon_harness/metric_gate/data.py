"""Metres, ENU for GLB, local right-handed Z-up for measurements."""

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
MAPPING = HERE.parents[1] / "TwinBridge" / "mapping"
sys.path.insert(0, str(MAPPING))
import observations as obs
import register as registration


def dump(f, x):
    Path(f).write_text(
        json.dumps(
            x,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
            default=lambda v: v.tolist() if isinstance(v, np.ndarray) else v.item(),
        )
    )


def read(f):
    return json.loads(Path(f).read_text())


def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def rigid(m):
    a = np.array(m, dtype=float)
    if (
        a.shape != (4, 4)
        or not np.isfinite(a).all()
        or not np.allclose(a[3], [0, 0, 0, 1])
        or not np.allclose(a[:3, :3].T @ a[:3, :3], np.eye(3), atol=1e-6)
        or abs(np.linalg.det(a[:3, :3]) - 1) > 1e-6
    ):
        raise ValueError("expected a rigid right-handed transform, without scale")
    return a


def matrix(cfg):
    if "navigation" in cfg:
        g = read(cfg["navigation"])
        if g["glb"] != sha(cfg["model"]):
            raise ValueError("navigation grid does not match GLB")
        return rigid(g["matrix"])
    return rigid(cfg.get("enu_from_local", np.eye(4)))


def inside(p, roi):
    return ((p >= roi[:3]) & (p <= roi[3:])).all(-1)


def model(file, T, roi):
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "tri"
        subprocess.run(["node", str(HERE / "mesh.mjs"), file, str(out)], check=True)
        groups = read(str(out) + ".json")
        mesh = np.fromfile(str(out) + ".bin", "<f4").reshape(-1, 3, 3)
    ids = np.repeat(np.arange(len(groups)), [s["count"] for s in groups])
    a = (mesh - T[:3, 3]) @ T[:3, :3]
    if not np.isfinite(a).all():
        raise ValueError("non-finite GLB")
    # Check the full node, including primitives outside the measured region.
    bounds = {}
    for group, start in zip(groups, np.cumsum([0] + [g["count"] for g in groups])):
        v = a[start : start + group["count"]].reshape(-1, 3)
        if not len(v):
            raise ValueError("empty GLB primitive")
        lo, hi = bounds.get(group["id"], (np.full(3, np.inf), np.full(3, -np.inf)))
        bounds[group["id"]] = (np.minimum(lo, v.min(0)), np.maximum(hi, v.max(0)))
    for group in groups:
        group["bounds_local_m"] = np.concatenate(bounds[group["id"]]).tolist()
    area = np.linalg.norm(np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), axis=1) * 0.5
    use = (area > 1.0e-9) & (a.min(1) <= roi[3:]).all(1) & (a.max(1) >= roi[:3]).all(1)
    if not np.any(use):
        raise ValueError("no triangles in requested bounds")
    return a[use], ids[use], groups


def surface(a, roi, step, limit=450000):
    # Stratified area sampling. Each sample has equal weight even on huge floor faces.
    b = a[:, 1] - a[:, 0]
    c = a[:, 2] - a[:, 0]
    area = np.linalg.norm(np.cross(b, c), axis=1) * 0.5
    n = min(limit, max(100, int(area.sum() / step**2)))
    rng = np.random.default_rng(51)
    ix = np.searchsorted(area.cumsum(), (np.arange(n) + rng.random(n)) * area.sum() / n)
    u, v = rng.random((2, n, 1))
    r = np.sqrt(u)
    p = a[ix, 0] + r * ((1 - v) * b[ix] + v * c[ix])
    ok = inside(p, roi)
    if ok.sum() < 80:
        raise ValueError("too little model surface in ROI")
    return p[ok], ix[ok]


def xyz(path):
    ext = path.suffix.lower()
    if ext == ".npy":
        a = np.load(path, allow_pickle=False)
    elif ext in (".las", ".laz"):
        import laspy

        a = laspy.read(path).xyz
    elif ext in (".ply", ".pcd"):
        with open(path, "rb") as f:
            meta = {}
            attrs = []
            vertex = False
            for i in range(500):
                row = f.readline().decode("ascii").strip().split()
                if not row:
                    continue
                name = row[0].lower()
                meta[name] = row[1:]
                if name == "element":
                    vertex = row[1] == "vertex"
                if name == "element" and vertex:
                    count = int(row[2])
                if name == "property" and vertex:
                    attrs.append((row[2], row[1]))
                if name in ("end_header", "data"):
                    break
            else:
                raise ValueError("invalid point file header")
            if ext == ".pcd":
                fields = meta["fields"]
                count = int(meta["points"][0])
                fmt = meta["data"][0]
                if any(int(i) != 1 for i in meta.get("count", [])):
                    raise ValueError("PCD requires scalar fields")
                attrs = [(n, "<" + k.lower() + s) for n, k, s in zip(fields, meta["type"], meta["size"])]
            else:
                fmt = meta["format"][0]
                fields = [k for k, _ in attrs]
                types = {
                    "float": "f4",
                    "float32": "f4",
                    "double": "f8",
                    "float64": "f8",
                    "uchar": "u1",
                    "uint": "u4",
                    "int": "i4",
                    "short": "i2",
                    "ushort": "u2",
                    "char": "i1",
                }
                attrs = [(k, (">" if fmt == "binary_big_endian" else "<") + types[t]) for k, t in attrs]
            if fmt == "ascii":
                a = np.loadtxt(f, usecols=[fields.index(c) for c in "xyz"], max_rows=count)
            elif fmt in ("binary", "binary_big_endian", "binary_little_endian"):
                v = np.fromfile(f, dtype=attrs, count=count)
                a = np.column_stack([v[c] for c in "xyz"])
            else:
                raise ValueError("use ASCII or uncompressed binary point cloud")
            if len(a) != count:
                raise ValueError("truncated point cloud")
    else:
        raise ValueError("expected .ply .pcd .npy .las or .laz")
    a = np.asarray(a, float)
    if a.ndim != 2 or a.shape[1] != 3 or not np.isfinite(a).all() or len(a) < 80:
        raise ValueError("invalid XYZ")
    return a


def scans(config, key):
    out = []
    for s in config[key]:
        f = Path(s["path"])
        scale = float(s.get("scale_to_m", 1))
        if not np.isfinite(scale) or scale <= 0:
            raise ValueError("invalid point unit scale")
        p = xyz(f) * scale
        meta = f.with_name("session.json")
        origin = s.get("origin_m")
        faults = []
        if meta.exists() and f.name == "scan.ply":
            doc = read(meta)
            h = doc["summary"]
            if h["frame"] != "leveled_O" or h["points"] != len(p) or s.get("scale_to_m", 1) != 1:
                raise ValueError("TwinBridge PLY is in metres, check frame and point count")
            poses = np.array([[r["body_O"][a] for a in ("x", "y", "z", "yaw")] for r in doc["path"]])
            s = dict(s, epoch=h["epoch"], base_z_m=float(np.median(poses[:, 2])))
            sensors = (
                poses[:, :3]
                + 0.295 * np.c_[np.cos(poses[:, 3]), np.sin(poses[:, 3]), np.zeros(len(poses))]
            )
            motion = np.linalg.norm(np.ptp(sensors, axis=0))
            if motion < 0.06:
                origin = np.median(sensors, axis=0)
            else:
                origin = None
                faults.append("moving_merged_scan_without_per_ray_poses")
            if h.get("level_calibration") == "previous":
                faults.append("previous_level_calibration")
            if h.get("truncated"):
                faults.append("truncated_observations")
        if not s.get("epoch"):
            raise ValueError("provide odometry epoch for each scan")
        if origin is None:
            faults.append("no_ray_origin")
        else:
            origin = np.asarray(origin, float)
            if origin.shape != (3,) or not np.isfinite(origin).all():
                raise ValueError("invalid origin")
        out.append(
            {
                "p": p,
                "origin": origin,
                "epoch": s["epoch"],
                "base": s.get("base_z_m"),
                "sha": sha(f),
                "faults": faults,
            }
        )
    if not out:
        raise ValueError("missing " + key)
    return out


def align(train, targets, cfg):
    source = np.vstack([s["p"] for s in train])
    if "local_from_scan" in cfg:
        return rigid(cfg["local_from_scan"]), {"method": "supplied", "accepted": True}
    if train[0]["base"] is None:
        raise ValueError("need base_z_m for automatic leveling")
    F, stats = obs.horizontal(source, train[0]["base"])
    q = obs.apply(source, F)
    result = registration.register(q, targets)
    result.update(method="level + multistart XY/yaw + ICP", floor=stats)
    return rigid(result["best"]["matrix"]) @ F, result
