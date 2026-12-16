"""Read-only campus assets and the mutable state of one robot."""
import base64
import json
import math
from collections import deque
from pathlib import Path

from .protocol import ObstaclePatch, OdomSample, Pose, wrap

CAMPUS = Path(__file__).resolve().parents[1] / "blender_tsinghua_harbor"


class World:
    def __init__(self, root=CAMPUS):
        self.manifest = json.loads((root / "campus_manifest.json").read_text(encoding="utf8"))
        self.navigation = self.manifest["navigation"]
        self.nodes = {k: tuple(v) for k, v in self.navigation["waypoints_m"].items()}
        frame = self.manifest["frame"]
        cal = frame["calibration"]
        u, v = frame["origin_pixel_z18"]
        self.u0 = cal["tile_x_range"][0] * 256 + u
        self.v0 = cal["tile_y_range"][0] * 256 + v
        self.scale = 256 * 2 ** cal["zoom"]
        self.mpp = cal["meters_per_pixel"]

        g = json.loads((root / "traversability_grid.json").read_text())
        self.width, self.height = g["width"], g["height"]
        self.min_e, self.min_n = g["min_e"], g["min_n"]
        self.res = g["resolution_m"]
        self.base_grid = base64.b64decode(g["data_b64"], validate=True)
        if len(self.base_grid) != self.width * self.height or max(self.base_grid) > 2:
            raise ValueError("invalid campus grid")
        self._grid = bytearray(self.base_grid)
        self.patches = []
        self.W_T_O = None
        self.latest_jpeg = None
        self.history = deque(maxlen=1000)

    def enu_to_gcj(self, e, n):
        u = (self.u0 + e / self.mpp) / self.scale
        v = (self.v0 - n / self.mpp) / self.scale
        return u * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * v))))

    def gcj_to_enu(self, lng, lat):
        if not -180 <= lng <= 180 or not -85.052 <= lat <= 85.052:
            raise ValueError("outside Web Mercator")
        u = (lng + 180) / 360 * self.scale
        v = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) * self.scale / 2
        return (u - self.u0) * self.mpp, (self.v0 - v) * self.mpp

    def cell(self, e, n):
        return math.floor((e - self.min_e) / self.res), math.floor((n - self.min_n) / self.res)

    def center(self, i, j):
        return self.min_e + (i + 0.5) * self.res, self.min_n + (j + 0.5) * self.res

    def inside(self, i, j):
        return 0 <= i < self.width and 0 <= j < self.height

    def require_inside(self, e, n):
        if not self.inside(*self.cell(e, n)):
            raise ValueError("outside campus grid")

    def effective_grid(self):
        """Row-major unsigned bytes, row zero is south."""
        return self._grid

    def patch_obstacle(self, e, n, radius_m, label="obstacle"):
        p = ObstaclePatch.parse(dict(e=e, n=n, radius_m=radius_m, label=label))
        self.require_inside(e, n)
        # Block every square touched by the disk, even for sub-cell patches.
        i0, j0 = self.cell(e - radius_m, n - radius_m)
        i1, j1 = self.cell(e + radius_m, n + radius_m)
        half = self.res / 2
        for j in range(max(0, j0 - 1), min(self.height, j1 + 1)):
            for i in range(max(0, i0 - 1), min(self.width, i1 + 1)):
                x, y = self.center(i, j)
                if math.hypot(max(0, abs(e-x)-half), max(0, abs(n-y)-half)) <= radius_m:
                    self._grid[j * self.width + i] = 2
        self.patches.append(p)

    def clear_patches(self):
        self._grid[:] = self.base_grid
        self.patches.clear()

    def update_anchor(self, world_pose: Pose, odom_sample: OdomSample):
        w, o = world_pose, odom_sample
        a = wrap(w.yaw - o.yaw)
        c, s = math.cos(a), math.sin(a)
        self.W_T_O = Pose(w.x - c*o.x + s*o.y, w.y - s*o.x - c*o.y, w.z - o.z, a)

    def apply_odom(self, odom_sample: OdomSample) -> Pose:
        t, o = self.W_T_O, odom_sample
        if t is None:
            raise ValueError("odometry is not anchored")
        c, s = math.cos(t.yaw), math.sin(t.yaw)
        return Pose(t.x + c*o.x - s*o.y, t.y + s*o.x + c*o.y, t.z + o.z, wrap(t.yaw + o.yaw))
