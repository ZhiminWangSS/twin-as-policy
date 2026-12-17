"""One session. Serialize samples, but allow stop to interrupt a pending visual fix."""
import math
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict

from .planner import NoRoute, Planner, next_action
from .protocol import ActionCommand, Pose
from .relocalizer import MockRelocalizer, RelocError
from .world import World


class Policy:
    def __init__(self, reloc=None, reloc_interval_s=10., reloc_interval_m=5.,
                 allow_stairs=False, start="Go2", clock=None):
        self.clock = clock or (lambda: time.monotonic())
        self.world = World()
        self.planner = Planner(self.world, allow_stairs)
        self.reloc = reloc or MockRelocalizer()
        self.interval_s, self.interval_m = reloc_interval_s, reloc_interval_m
        if not all(math.isfinite(x) and x > 0 for x in (reloc_interval_s, reloc_interval_m)):
            raise ValueError("relocalization intervals must be positive")
        self.initial = Pose(*self.world.nodes[start], 0.)
        self.goal = None
        self.stopped = False
        self.generation = 0
        self.lock = threading.RLock()
        self.step_lock = threading.Lock()
        self.worker = ThreadPoolExecutor(max_workers=1)
        self._reset()

    def _reset(self):
        self.world.W_T_O = None
        self.prev = self.confidence = self.pending = None
        self.travel = self.last_fix = 0.

    def pause(self, stopped):
        with self.lock:
            self.stopped = stopped
            self.generation += 1
            self._reset()

    def _project_3f_pose(self, pose, max_dist_m=1.5):
        if pose.z <= 4.5:
            return pose
        router, f = self.planner.indoor_router, self.world.floor
        i, j = f.cell(pose.x, pose.y)
        if router.walkable(i, j):
            return pose
        best, dist = None, max_dist_m
        max_r = math.ceil(max_dist_m / f.res)
        for r in range(1, max_r + 1):
            for d in range(-r, r + 1):
                for u, v in ((i+d, j-r), (i+d, j+r), (i-r, j+d), (i+r, j+d)):
                    if router.walkable(u, v):
                        e, n = f.center(u, v)
                        delta = math.hypot(pose.x - e, pose.y - n)
                        if delta < dist:
                            best, dist = Pose(e, n, pose.z, pose.yaw), delta
            if best is not None and dist <= (r + .5) * f.res:
                return best
        if best is None:
            raise RelocError("visual pose outside 3F walkable margin")
        return best

    def _accept(self, result, odom):
        w = self.world
        if not .5 <= result.confidence <= 1:
            raise RelocError("low visual confidence")
        w.require_inside(result.x, result.y)
        for p in result.obstacle_patches:
            w.require_inside(p.e, p.n)
        for p in result.obstacle_patches:
            w.patch_obstacle(**asdict(p))
        pose = self._project_3f_pose(Pose(*result.xyz, result.yaw))
        if odom:
            w.update_anchor(pose, odom)
        self.confidence = result.confidence
        return pose

    def _track(self, jpeg, odom, source):
        w = self.world
        now = self.clock()
        if odom.stamp <= self.prev.stamp:
            raise RelocError("non-increasing odometry stamp")
        self.travel += math.dist(self.prev.xyz, odom.xyz)
        self.prev = odom
        fixed = False
        if self.pending:
            future, sample = self.pending
            if future.done():
                self.pending = None
                # The fix describes the submitted frame, not the current body pose.
                self._accept(future.result(), sample)
                fixed = True
        due = now - self.last_fix >= self.interval_s or self.travel + 1e-9 >= self.interval_m
        if due and not self.pending and not fixed:
            hint = w.apply_odom(odom)
            self.last_fix, self.travel = now, 0.
            if self.reloc.background_refresh:
                job = self.worker.submit(self.reloc.relocalize, jpeg, hint, w, source)
                self.pending = job, odom
            else:
                self._accept(self.reloc.relocalize(jpeg, hint, w, source), odom)
                fixed = True
        return w.apply_odom(odom), fixed

    def step(self, jpeg, odom=None, frame_source=""):
        mode = "dual_rate" if odom else "pure_image"
        w = self.world
        with self.step_lock:
            with self.lock:
                w.latest_jpeg = jpeg
                if self.stopped:
                    return ActionCommand("stop", reason="paused", mode=mode)
                generation = self.generation
                bootstrap = odom is None or w.W_T_O is None
                hint = w.history[-1] if w.history else self.initial
            try:
                # A stop/resume can invalidate a blocking bootstrap or image-only fix.
                if bootstrap:
                    result = self.reloc.relocalize(jpeg, hint, w, frame_source)
                with self.lock:
                    if self.generation != generation:
                        raise RelocError("interrupted by stop/resume")
                    if bootstrap:
                        self._reset()
                        self.last_fix, self.prev = self.clock(), odom
                        pose, fixed = self._accept(result, odom), True
                    else:
                        pose, fixed = self._track(jpeg, odom, frame_source)
                    w.require_inside(pose.x, pose.y)
                    w.history.append(pose)
                    return self._command(pose, fixed, mode)
            except (RelocError, ValueError, OverflowError) as exc:
                with self.lock:
                    self._reset()
                return ActionCommand("stop", reason=str(exc), mode=mode)

    def _command(self, pose, fixed, mode):
        w = self.world
        try:
            if not self.goal:
                raise NoRoute("no goal")
            if pose.z <= .85 and not self.planner.walkable(*w.cell(pose.x, pose.y)):
                raise NoRoute("body is in a blocked cell")
            path = self.planner.plan(pose, self.goal)
            tolerance = w.floor.res if min(pose.z, path[-1][2]) > 4.5 else .85
            cmd = next_action(pose, path, goal_tol_m=tolerance)
            if cmd.action == "move_to" and not self.planner.verified_segment(pose.xyz, path[1]):
                cmd = ActionCommand("stop", reason="unverified graph segment",
                                    remaining_m=cmd.remaining_m, path_preview_enu=path)
        except NoRoute as exc:
            cmd = ActionCommand("stop", reason=str(exc))
        lng, lat = w.enu_to_gcj(pose.x, pose.y)
        cmd.twin_pose, cmd.gcj02 = pose, dict(lng=lng, lat=lat)
        cmd.relocalized, cmd.reloc_confidence, cmd.mode = fixed, self.confidence, mode
        return cmd
