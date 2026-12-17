import math
import os
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import cKDTree

from data import dump
from heat import C, colors

ink = "#1a3440"
muted = "#55727c"
bg = "#f0f4f5"


@lru_cache(None)
def font(n):
    for f in [
        os.getenv("GATE_FONT", ""),
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]:
        if f and Path(f).is_file():
            return ImageFont.truetype(f, n)
    return ImageFont.load_default(size=n)


def txt(draw, xy, s, n=19, fill=ink, anchor="lm"):
    draw.text(xy, str(s), font=font(n), fill=fill, anchor=anchor)


def contour(a, k, h):
    line = []
    for i in range(3):
        x = a[:, i]
        y = a[:, (i + 1) % 3]
        m = (x[:, k] > h) != (y[:, k] > h)
        p = x[m]
        v = y[m] - p
        line.append((np.where(m)[0], p + (h - p[:, k, None]) / v[:, k, None] * v))
    ii, q = zip(*line)
    ids = np.concatenate(ii)
    v = np.concatenate(q)
    return v[np.argsort(ids)].reshape(-1, 2, 3)


def frame(draw, x0, y0, lo, hi, scale):
    w, h = (hi - lo) * scale
    draw.rectangle((x0, y0, x0 + w, y0 + h), fill=bg, outline="#b5cbd2")

    def pt(x, y):
        return x0 + (x - lo[0]) * scale, y0 + (hi[1] - y) * scale

    for i in range(math.ceil(lo[0]), math.ceil(hi[0])):
        x, y = pt(i, lo[1])
        draw.line((x, y, x, y0), fill="#c8d7dd")
        txt(draw, (x, y + 19), i, 16, muted, "mm")
    for j in range(math.ceil(lo[1]), math.ceil(hi[1])):
        x, y = pt(lo[0], j)
        draw.line((x, y, x + w, y), fill="#c8d7dd")
        txt(draw, (x - 10, y), j, 16, muted, "rm")
    return pt


def tile(draw, o, roi, x0, y0, W, H, key, tri, cell_out):
    lo, hi = roi[:2], roi[3:5]
    scale = min(W / (hi[0] - lo[0]), H / (hi[1] - lo[1]))
    z = key in (0, 1, 2)
    w, h = (hi - lo) * scale
    txt(
        draw,
        (x0, y0 + 14),
        {
            0: "01   地面",
            1: "02   桌面候选",
            2: "03   上方水平面",
            "xy": "水平偏差   /   墙、立柱与家具",
            "coverage": "模型表面采样   /   正投影",
        }[key],
        22,
    )
    y0 += 54
    pt = frame(draw, x0, y0, lo, hi, scale)
    if key == "coverage":
        p = o["a"]
        v = np.where(o["vis"], 0.0, np.nan)
        i = np.argsort(o["vis"])
        p = p[i]
        v = v[i]
        c = colors(v)
        c[o["conflict"][i]] = C
    elif key == "xy":
        a = o["wall"]
        p = o["p"][a]
        v = np.linalg.norm(o["delta"][a, :2], axis=1)
        c = colors(v)
    else:
        a = o["bands"] == key
        p = o["p"][a]
        v = o["dz"][a]
        c = colors(v, True)
    for (x, y, _), color in zip(p, c):
        u, t = pt(x, y)
        r = max(1, min(3, scale * 0.025))
        draw.rectangle([u - r, t - r, u + r, t + r], fill=tuple(color))
    for line in contour(tri, 2, 1.51):
        a, b = [pt(*q[:2]) for q in line]
        if (
            max(a[0], b[0]) < x0
            or min(a[0], b[0]) > x0 + w
            or max(a[1], b[1]) < y0
            or min(a[1], b[1]) > y0 + h
        ):
            continue
        draw.line([a, b], fill="#46616b", width=1)
    if key != "coverage":
        group = np.floor(p[:, :2]).astype(int)
        lst = []
        for x, y in np.unique(group, axis=0):
            sel = np.all(group == [x, y], 1) & np.isfinite(v)
            if sel.sum() < 8:
                continue
            med = float(np.median(v[sel]))
            q90 = float(np.percentile(abs(v[sel]), 90))
            record = {
                "cell_xy_m": [int(x), int(y)],
                "n": int(sel.sum()),
                "median_m": med,
                "abs_p90_m": q90,
            }
            if key == "xy":
                record["median_dxy_m"] = np.median(o["delta"][o["wall"]][sel, :2], 0).tolist()
            lst.append(record)
            if scale < 53:
                continue
            u, t = pt(x + 0.5, y + 0.5)
            if x0 + 23 < u < x0 + w - 23 and y0 + 12 < t < y0 + h - 12:
                name = f"{med * 100:+.0f}" if z else f"{q90 * 100:.0f}"
                draw.rounded_rectangle((u - 19, t - 10, u + 19, t + 10), 5, fill="#ffffff")
                txt(draw, (u, t), name, 14, ink, "mm")
        cell_out[str(key)] = lst
    txt(draw, (x0 + w, y0 + h + 38), "X / m", 15, muted, "rm")
    txt(draw, (x0 - 12, y0 - 14), "Y / m", 15, muted, "rm")


def charts(folder, cfg, tri, o, status):
    roi = np.array(cfg["roi"])
    cells = {}
    legend = "绿 <10 cm     黄 10–20 cm     红 >20 cm     灰 未知"
    for name, keys, title, sub in [
        ("xy", ["xy"], "01     XY 水平误差", legend + "     ·     数字为每米格的 P90（cm）"),
        (
            "height",
            [0, 1, 2],
            "02     ΔZ 高度误差",
            "模型 − 实测     蓝 <−5 cm     绿 ±5 cm     红 >+5 cm     ·     数字为格内中位数（cm）",
        ),
        (
            "coverage",
            ["coverage"],
            "03     观测覆盖",
            "绿 有支持     灰 未知或被遮挡     紫 多视角冲突     ·     多层在 XY 重叠，覆盖率按三维采样面积统计",
        ),
    ]:
        multi = len(keys) > 1
        W = 595 if multi else 1030
        H = 568 if multi else 832
        im = Image.new("RGB", ((W + 79) * len(keys) + 65, H + 230), "white")
        d = ImageDraw.Draw(im)
        txt(d, (55, 35), title, 29)
        txt(d, (im.width - 36, 36), status, 21, "#a45c23", "rm")
        txt(d, (55, 79), sub, 18, muted)
        for j, k in enumerate(keys):
            tile(d, o, roi, 66 + j * (W + 79), 116, W, H, k, tri, cells)
        im.save(folder / (name + ".png"))
    dump(
        folder / "cells.json",
        {"step_m": 1, "layers": {"0": "floor", "1": "desk", "2": "overhead"}, "cells": cells},
    )
    sections = cfg.get("sections") or [
        {"axis": "x", "at": (roi[1] + roi[4]) / 2, "label": "X–Z"},
        {"axis": "y", "at": (roi[0] + roi[3]) / 2, "label": "Y–Z"},
    ]
    im = Image.new("RGB", (1310, 122 + 371 * len(sections)), "white")
    d = ImageDraw.Draw(im)
    txt(d, (58, 37), "04     垂直剖面", 29)
    txt(d, (1272, 36), status, 21, "#a45c23", "rm")
    txt(
        d,
        (58, 79),
        "深灰 实测点     浅灰 模型无观测     " + legend + "    ·    横纵坐标均为米",
        18,
        muted,
    )
    tree = cKDTree(o["a"])
    for j, s in enumerate(sections):
        i = {"x": 0, "y": 1}[s["axis"]]
        k = 1 - i
        v = s["at"]
        y = 109 + 371 * j
        txt(d, (65, y + 15), s["label"] + f"    {'XY'[i]}–Z    ·    {'XY'[k]} = {v:.2f} m", 21)
        lo = roi[[i, 2]]
        hi = roi[[i + 3, 5]]
        scale = min(1170 / (hi[0] - lo[0]), 263 / (hi[1] - lo[1]))
        pt = frame(d, 67, y + 51, lo, hi, scale)
        cloud = o["p"][abs(o["p"][:, k] - v) < s.get("half_thickness", 0.1)]
        for a in cloud:
            x, z = pt(a[i], a[2])
            d.ellipse((x - 1.7, z - 1.7, x + 1.7, z + 1.7), fill="#425762")
        for a, b in contour(tri, k, v):
            n = max(1, int(np.ceil(np.linalg.norm(a - b) / 0.055)))
            u = np.linspace(a, b, n + 1)
            dist, idx = tree.query((u[:-1] + u[1:]) / 2)
            rgb = colors(np.where(dist < 0.105, o["rev"][idx], np.nan))
            for A, D, col in zip(u, u[1:], rgb):
                d.line([pt(A[i], A[2]), pt(D[i], D[2])], fill=tuple(col), width=3)
    im.save(folder / "sections.png")
