"""Deterministic metric evaluation. All residuals are model minus observation in local metres."""

import numpy as np
from scipy.spatial import cKDTree

from bvh import query
from data import inside, obs, surface


def quant(d):
    d = np.asarray(d)
    d = d[np.isfinite(d)]
    if not len(d):
        return {"n": 0, "p50": None, "p90": None, "p95": None}
    a, b, c = np.percentile(d, [50, 90, 95])
    return {"n": len(d), "p50": float(a), "p90": float(b), "p95": float(c)}


def signed(d):
    d = d[np.isfinite(d)]
    if not len(d):
        return {"n": 0, "median": None, "abs_p90": None}
    return {
        "n": len(d),
        "median": float(np.median(d)),
        "mean": float(np.mean(d)),
        "abs_p90": float(np.percentile(abs(d), 90)),
    }


def validate_inputs(train, test):
    if len({s["epoch"] for s in train + test}) != 1:
        raise ValueError("different odometry epochs require separate alignment")
    if len({s["sha"] for s in train + test}) != len(train + test):
        raise ValueError("duplicate scan")
    if not any(s["origin"] is not None for s in train) or not any(s["origin"] is not None for s in test):
        return 0.0
    a = np.array([s["origin"] for s in train if s["origin"] is not None])
    b = np.array([s["origin"] for s in test if s["origin"] is not None])
    return float(cKDTree(a).query(b)[0].min())


def anchors(cfg, M):
    pairs = np.array(cfg.get("check_points", []), float)
    if len(pairs) < 3:
        return {"count": len(pairs), "verified": False}
    if pairs.shape != (len(pairs), 6) or not np.isfinite(pairs).all():
        raise ValueError("check points require scan xyz and independent local xyz")
    d = np.linalg.norm(obs.apply(pairs[:, :3], M) - pairs[:, 3:], axis=1)
    span = np.linalg.svd(pairs[:, :2] - pairs[:, :2].mean(0), compute_uv=False)[-1]
    return {
        "count": len(d),
        "max_m": float(d.max()),
        "spread_m": float(span),
        "verified": bool(span > 0.4 and d.max() <= cfg.get("control_limit_m", 0.075)),
    }


def horizontal_points(p):
    k = min(18, len(p))
    d, j = cKDTree(p).query(p, k=k)
    q = p[j] - p[j].mean(axis=1, keepdims=True)
    val, v = np.linalg.eigh(q.transpose(0, 2, 1) @ q)
    return (
        (d[:, -1] < 0.43)
        & (val[:, 1] > 1.0e-5)
        & (val[:, 0] < 0.12 * val[:, 1])
        & (abs(v[:, 2, 0]) > 0.93)
    )


def heights(p, tri):
    # Compare corresponding layers vertically. Nearest XYZ can fall on an unrelated chair leg or wall.
    flat = horizontal_points(p)
    normal = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    horizontal = abs(normal[:, 2]) > 0.96 * np.linalg.norm(normal, axis=1)
    dz = np.full(len(p), np.nan)
    bands = np.full(len(p), -1, "i1")
    for i, (lo, hi, from_top) in enumerate(
        [(-0.18, 0.24, True), (0.53, 1.28, True), (1.91, 5.5, False)]
    ):
        idx = np.flatnonzero((p[:, 2] >= lo) & (p[:, 2] < hi) & flat)
        use = horizontal & (tri[:, :, 2].mean(1) >= lo) & (tri[:, :, 2].mean(1) < hi)
        bands[idx] = i
        if not len(idx) or not use.any():
            continue
        # Orthogonal projection onto horizontal triangles in XY.
        # For overlapping surfaces use a vectorized XY bin index with barycentric heights.
        subset = tri[use]
        cells = np.floor(p[idx, :2] / 0.4).astype(int)
        keys, rev = np.unique(cells, axis=0, return_inverse=True)
        low = subset[:, :, :2].min(1)
        high = subset[:, :, :2].max(1)
        for j, key in enumerate(keys):
            ii = idx[rev == j]
            t = subset[((high >= key * 0.4) & (low <= (key + 1) * 0.4)).all(1)]
            if not len(t):
                continue
            u = t[:, 1] - t[:, 0]
            v = t[:, 2] - t[:, 0]
            d = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
            for aa in range(0, len(ii), 256):
                rows = ii[aa : aa + 256]
                x = p[rows, 0, None] - t[:, 0, 0]
                y = p[rows, 1, None] - t[:, 0, 1]
                r = (x * v[:, 1] - y * v[:, 0]) / d
                s = (y * u[:, 0] - x * u[:, 1]) / d
                h = t[:, 0, 2] + r * u[:, 2] + s * v[:, 2]
                valid = (r >= -1e-8) & (s >= -1e-8) & (r + s <= 1.0000001)
                z = (
                    np.max(np.where(valid, h, -np.inf), 1)
                    if from_top
                    else np.min(np.where(valid, h, np.inf), 1)
                )
                dz[rows] = np.where(np.isfinite(z), z - p[rows, 2], np.nan)
    return bands, dz


def visible(tri, s, views):
    # Reverse evaluation on area samples. Require an actual nearby return direction,
    # unoccluded by model AND measurement. Never score a missing beam as a wall.
    ok = np.zeros(len(s), bool)
    conflict = np.zeros(len(s), bool)
    good = np.zeros(len(s), bool)
    bad = np.zeros(len(s), bool)
    for p, o in views:
        if o is None:
            continue
        r = s - o
        l = np.linalg.norm(r, axis=1)
        v = p - o
        dl = np.linalg.norm(v, axis=1)
        use = dl > 0.1
        if not use.any():
            continue
        d, j = cKDTree(v[use] / dl[use, None]).query(r / np.maximum(0.001, l[:, None]))
        depth = dl[use][j]
        test = (l > 0.10) & (d < 0.026) & (d * l < 0.105) & (l <= depth + 0.085)
        a = np.flatnonzero(test)
        if not len(a):
            continue
        q, k = query(tri, s[a], o)
        a = a[(k >= 0) & (np.linalg.norm(q - s[a], axis=1) < 0.016)]
        ok[a] = True
        good[a[abs(depth[a] - l[a]) < 0.08]] = True
        bad[a[(depth[a] - l[a]) > 0.25]] = True
    conflict = good & bad
    return ok, conflict


def openings(walls, p, views):
    out = []
    for k, a in enumerate(walls):
        for b in walls[k + 1 :]:
            if a["axis"] != b["axis"] or abs(a["at"] - b["at"]) > 0.085:
                continue
            left, right = sorted([a, b], key=lambda w: w["lo"])
            gap = right["lo"] - left["hi"]
            if not 0.63 < gap < 2.7:
                continue
            i = a["axis"]
            at = (a["at"] + b["at"]) / 2
            passed = 0
            for cloud, o in views:
                if o is None:
                    continue
                delta = cloud - o
                with np.errstate(divide="ignore", invalid="ignore"):
                    u = (at - o[i]) / delta[:, i]
                    h = o[2] + u * delta[:, 2]
                    v = o[1 - i] + u * delta[:, 1 - i]
                passed += int(
                    (
                        (u > 0.01)
                        & (u < 0.95)
                        & (v > left["hi"])
                        & (v < right["lo"])
                        & (h > 0.3)
                        & (h < 1.8)
                    ).sum()
                )
            if passed >= 20:
                out.append(
                    {
                        "axis": i,
                        "at": at,
                        "from_m": left["hi"],
                        "to_m": right["lo"],
                        "width_m": gap,
                        "crossing_rays": passed,
                        "kind": "opening_or_glass_unverified",
                    }
                )
    return out


def critical(cfg, p, tri):
    # Signed coordinate of a measured face in a small hand-specified support box.
    # Width and centre are derived from two independently observed jambs.
    checks = []
    for spec in cfg.get("critical", []):
        axis = int(spec["axis"])
        planes = []
        for b in spec["boxes"]:
            roi = np.asarray(b, float)
            v = p[inside(p, roi), axis]
            a = tri[inside(tri.mean(1), roi) & (np.ptp(tri[:, :, axis], axis=1) < 0.008)]
            if not len(a) or len(v) < 20:
                break
            area = np.linalg.norm(np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), axis=1)
            planes.append([float(np.median(v)), float(np.average(a[:, :, axis].mean(1), weights=area))])
        row = {"name": spec["name"], "planes": planes, "ok": False}
        if len(planes) == len(spec["boxes"]) and len(planes) in (1, 2):
            error = np.subtract(*np.array(planes).T[::-1])
            row.update(
                center_error_m=float(np.mean(error)), ok=bool(max(abs(error)) <= spec["tolerance_m"])
            )
            if len(planes) == 2:
                w = np.abs(np.diff(np.array(planes), axis=0)[0])
                row.update(
                    width_m=w.tolist(),
                    width_error_m=float(w[1] - w[0]),
                    ok=row["ok"] and abs(w[1] - w[0]) <= spec.get("width_tolerance_m", 0.05),
                )
        checks.append(row)
    return checks


def evaluate(cfg, mesh, scans, M):
    tri, gid, groups = mesh
    roi = np.array(cfg["roi"])
    views = [
        (obs.apply(s["p"], M), None if s["origin"] is None else obs.apply(s["origin"], M)) for s in scans
    ]
    allp = obs.sparse(np.vstack([z[0] for z in views]), 0.05)
    p = allp[inside(allp, roi)]
    if len(p) < 100:
        raise ValueError("insufficient scan overlap in ROI")
    q, k = query(tri, p)
    delta = q - p
    d = np.linalg.norm(delta, axis=1)
    a, face = surface(tri, roi, cfg.get("sample_m", 0.06))
    vis, conflict = visible(tri, a, views)
    rev = cKDTree(p).query(a)[0]
    rev[~vis] = np.nan
    bands, dz = heights(p, tri)
    names = ["floor", "desk", "overhead"]
    wall = (p[:, 2] > 0.22) & (p[:, 2] < 2.36) & (bands < 0)
    upper = p[:, 2][bands == 2]
    top = None
    if len(upper) >= 40:
        bins = np.round(upper / 0.02).astype(int)
        h = np.bincount(bins).argmax() * 0.02
        top = float(np.median(upper[abs(upper - h) < 0.045]))
    walls = obs.walls(p)
    sk = {
        "horizontal_mode_m": top,
        "wall_runs": walls,
        "desk_candidates": obs.desks(p),
        "opening_candidates": openings(walls, p, views),
        "floor_observation_m": float(np.median(p[bands == 0, 2])) if (bands == 0).any() else None,
    }
    node = np.array([x["id"] for x in groups])
    ids = node[gid[k]]
    rs = node[gid[face]]
    objects = []
    for obj in np.unique(rs):
        ii = ids == obj
        jj = rs == obj
        use = ii & (d < 0.45)
        offsets = delta[use]
        group = next(g for g in groups if g["id"] == obj)
        item = {
            "id": int(obj),
            "name": group["name"],
            "bounds_local_m": group["bounds_local_m"],
            "coverage": float(vis[jj].mean()),
            "forward": quant(d[ii]),
            "reverse": quant(rev[jj]),
        }
        if len(offsets) >= 30:
            v = np.median(offsets, axis=0)
            item["projected_coverage"] = float((cKDTree(q[use]).query(a[jj])[0] < 0.105).mean())
            item.update(
                median_delta_m=v.tolist(),
                support=len(offsets),
                mad_m=np.median(abs(offsets - v), axis=0).tolist(),
            )
        objects.append(item)
    metrics = {
        "points": len(p),
        "outside_roi": len(allp) - len(p),
        "samples": len(a),
        "coverage": float(vis.mean()),
        "conflicts": int(conflict.sum()),
        "forward": quant(d),
        "reverse": quant(rev),
        "xy": quant(np.linalg.norm(delta[wall, :2], axis=1)),
        "layers": {name: signed(dz[bands == i]) for i, name in enumerate(names)},
        "critical": critical(cfg, p, tri),
        "objects": objects,
    }
    return {
        "p": p,
        "q": q,
        "delta": delta,
        "d": d,
        "a": a,
        "face": face,
        "rev": rev,
        "vis": vis,
        "conflict": conflict,
        "bands": bands,
        "dz": dz,
        "ids": ids,
        "wall": wall,
        "views": views,
        "metrics": metrics,
        "skeleton": sk,
    }
