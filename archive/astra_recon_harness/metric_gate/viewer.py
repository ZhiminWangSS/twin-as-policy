"""Produce a stand-alone local report. No service, telemetry, CDN or credentials."""

import base64
import json

import numpy as np

from data import HERE
from heat import colors


def b64(b):
    return base64.b64encode(b).decode()


def write(folder, report, o, verts, tint):
    assets = HERE.parents[1] / "assets" / "three-0.170.0"
    page = (HERE / "viewer.html").read_text()
    roi = report["roi"]
    p = o["p"]

    def xyz(a):
        return b64(
            np.clip(np.rint((a - roi[:3]) / (roi[3:] - roi[:3]) * 65535), 0, 65535)
            .astype("<u2")
            .tobytes()
        )

    info = {
        "name": report["name"],
        "state": report["state"],
        "flags": report["flags"],
        "failed": report["failed_checks"],
        "roi": roi.tolist(),
        "baseline": report["baseline_m"],
        "limit": report["p90_limit_m"],
        "sha": report["model_sha256"][:12],
        "m": report["metrics"],
        "patch": report["patch"],
        "origins": [v.tolist() for _, v in o["views"] if v is not None],
        "images": [
            "data:image/png;base64," + b64((folder / (k + ".png")).read_bytes())
            for k in ("xy", "height", "sections", "coverage")
        ],
        "mov": xyz(verts),
        "col": b64(tint.tobytes()),
        "p": xyz(p),
        "pc": b64(colors(o["d"]).tobytes()),
        "heights": b64(o["dz"].astype("<f4").tobytes()),
        "zc": b64(colors(o["dz"], True).tobytes()),
        "err": b64(np.rint(o["delta"] * 1000).clip(-32768, 32767).astype("<i2").tobytes()),
    }
    for k, name in [("__LIB__", "three.js"), ("__CTRL__", "controls/OrbitControls.js")]:
        page = page.replace(k, b64((assets / name).read_bytes()))
    page = page.replace("__LICENSE__", (assets / "LICENSE.txt").read_text())
    (folder / "report.html").write_text(
        page.replace(
            "__DATA__",
            json.dumps(info, ensure_ascii=False, allow_nan=False, default=lambda x: x.tolist()).replace(
                "<", "\\u003c"
            ),
        )
    )
