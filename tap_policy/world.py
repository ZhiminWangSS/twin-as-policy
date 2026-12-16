"""Read-only campus assets and the mutable state of one robot."""
import base64
import hashlib
import json
import math
from collections import deque
from pathlib import Path

from .protocol import ObstaclePatch, OdomSample, Pose, wrap

CAMPUS = Path(__file__).resolve().parents[1] / "blender_tsinghua_harbor"


class FloorGrid:
    """TwinBridge V2 raster. All public point arguments are campus ENU metres."""
    def __init__(self, root):
        raw = (root / "navigation.json").read_bytes()
        # Pinned by TwinBridge/web/official.js. The clearance mask and pose
        # transform are only valid for this version of the simulation model.
        if hashlib.sha256(raw).hexdigest() != "32ccfaacf5190040982f69b2c6465b3ba89482877d00b0e42096bfb29439d9f3":
            raise ValueError("unexpected 3F navigation grid")
        spec = json.loads(raw)
        self.width, self.height = spec["width"], spec["height"]
        self.min_e, self.min_n = spec["origin"]
        self.res, self.radius = spec["cell"], spec["radius"]
        t = spec["matrix"]
        self.e, self.n, self.z = (row[3] for row in t[:3])
        rotation = math.atan2(t[1][0], t[0][0])
        self.c, self.s = math.cos(rotation), math.sin(rotation)
        grid = bytearray()
        for run in spec["runs"]:
            count, kind = divmod(run, 32)
            grid.extend(bytes([kind]) * count)
        if len(grid) != self.width * self.height or max(grid) > 16:
            raise ValueError("invalid 3F grid")
        self.base_grid = bytes(grid)
        self.grid = grid

    def local(self, e, n):
        x, y = e - self.e, n - self.n
        return self.c*x + self.s*y, -self.s*x + self.c*y

    def world(self, x, y):
        return self.e + self.c*x - self.s*y, self.n + self.s*x + self.c*y

    def cell(self, e, n):
        x, y = self.local(e, n)
        return math.floor((x-self.min_e)/self.res), math.floor((y-self.min_n)/self.res)

    def center(self, i, j):
        return self.world(self.min_e + (i+.5)*self.res, self.min_n + (j+.5)*self.res)

    def inside(self, i, j):
        return 0 <= i < self.width and 0 <= j < self.height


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
        self.floor = FloorGrid(root)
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
        # Patches have no floor field. Conservatively apply them to both.
        self._block_disk(self, self._grid, e, n, radius_m)
        self._block_disk(self.floor, self.floor.grid, e, n, radius_m + self.floor.radius)
        self.patches.append(p)

    @staticmethod
    def _block_disk(layer, grid, e, n, radius_m):
        if isinstance(layer, FloorGrid):
            e, n = layer.local(e, n)
        # Block every square touched by the disk, even for sub-cell patches.
        def bounds(coord, origin, count):
            low = math.floor((coord-radius_m-origin)/layer.res)
            high = math.floor((coord+radius_m-origin)/layer.res)
            return range(max(0, low-1), min(count, high+1))

        half = layer.res / 2
        cols = bounds(e, layer.min_e, layer.width)
        for j in bounds(n, layer.min_n, layer.height):
            y = layer.min_n + (j+.5)*layer.res
            for i in cols:
                x = layer.min_e + (i+.5)*layer.res
                if math.hypot(max(0, abs(e-x)-half), max(0, abs(n-y)-half)) <= radius_m:
                    grid[j * layer.width + i] = 2

    def clear_patches(self):
        self._grid[:] = self.base_grid
        self.floor.grid[:] = self.floor.base_grid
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
