"""Ground BVH routing, multi-level manifest routing, and bounded body steps."""
import heapq
import math

from .protocol import ActionCommand, Pose, wrap


class NoRoute(ValueError):
    pass


class Planner:
    def __init__(self, world, allow_stairs=False):
        self.world = world
        self.allow_stairs = allow_stairs
        self.grid = world.effective_grid()
        self.adj = {name: {} for name in world.nodes}
        for edge in world.navigation["edges"]:
            if edge["mode"] == "stair" and not allow_stairs:
                continue
            a, b = edge["start"], edge["end"]
            # Treat surveyed links as reversible, including the lift.
            self.adj[a][b] = self.adj[b][a] = edge["length_m"]

    def walkable(self, i, j):
        w = self.world
        return w.inside(i, j) and self.grid[j * w.width + i] <= int(self.allow_stairs)

    def snap(self, point):
        w = self.world
        x, y, z = point
        w.require_inside(x, y)
        i, j = w.cell(x, y)
        if self.walkable(i, j):
            return tuple(point)
        # Expand square rings until even the closest unvisited centre is farther.
        best, distance = None, math.inf
        for r in range(1, max(w.width, w.height)):
            for d in range(-r, r + 1):
                for u, v in ((i+d, j-r), (i+d, j+r), (i-r, j+d), (i+r, j+d)):
                    if self.walkable(u, v):
                        e, n = w.center(u, v)
                        delta = math.hypot(x-e, y-n)
                        if delta < distance:
                            best, distance = (e, n, z), delta
            if distance <= (r + .5) * w.res:
                return best
        if best is None:
            raise NoRoute("no walkable cell")
        return best

    def visible(self, a, b):
        """Traverse actual ENU line, including both neighbours at a vertex."""
        w = self.world
        i, j = w.cell(*a[:2])
        u, v = w.cell(*b[:2])
        if not self.walkable(i, j) or not self.walkable(u, v):
            return False
        dx, dy = b[0] - a[0], b[1] - a[1]
        sx, sy = (1 if dx > 0 else -1), (1 if dy > 0 else -1)
        while (i, j) != (u, v):
            tx = ((w.min_e + (i + (sx > 0)) * w.res - a[0]) / dx if i != u else math.inf)
            ty = ((w.min_n + (j + (sy > 0)) * w.res - a[1]) / dy if j != v else math.inf)
            if math.isclose(tx, ty, abs_tol=1e-12):
                if not self.walkable(i+sx, j) or not self.walkable(i, j+sy):
                    return False
                i, j = i+sx, j+sy
            elif tx < ty:
                i += sx
            else:
                j += sy
            if not self.walkable(i, j):
                return False
        return True

    def _astar(self, start, goal):
        queue = [(0, 0, start)]
        costs, parent = {start: 0}, {}
        while queue:
            _, g, cell = heapq.heappop(queue)
            if g != costs[cell]:
                continue
            if cell == goal:
                path = [cell]
                while cell != start:
                    cell = parent[cell]
                    path.append(cell)
                return path[::-1]
            i, j = cell
            for di, dj in ((1,0), (-1,0), (0,1), (0,-1), (1,1), (1,-1), (-1,1), (-1,-1)):
                nxt = i+di, j+dj
                if not self.walkable(*nxt):
                    continue
                if di and dj and not (self.walkable(i+di, j) and self.walkable(i, j+dj)):
                    continue
                cost = g + math.hypot(di, dj)
                if cost < costs.get(nxt, math.inf):
                    costs[nxt], parent[nxt] = cost, cell
                    heapq.heappush(queue, (cost + math.dist(nxt, goal), cost, nxt))
        raise NoRoute("no traversable ground route")

    def _ground(self, start, goal):
        w = self.world
        a, b = self.snap(start), self.snap(goal)
        if self.visible(a, b):
            return [a, b]
        cells = self._astar(w.cell(*a[:2]), w.cell(*b[:2]))
        # Include both endpoint cell centres for clicks close to an obstacle.
        raw = [a] + [(*w.center(*cell), a[2]) for cell in cells] + [b]
        out, i = [a], 0
        while i < len(raw) - 1:
            j = len(raw) - 1
            while j > i and not self.visible(raw[i], raw[j]):
                j -= 1
            if j == i:
                raise NoRoute("disconnected path")
            out.append(raw[j])
            i = j
        return out

    def _unpatched(self, a, b):
        dx, dy = b[0]-a[0], b[1]-a[1]
        for p in self.world.patches:
            t = ((p.e-a[0])*dx + (p.n-a[1])*dy) / (dx*dx + dy*dy or 1)
            t = max(0, min(1, t))
            if math.hypot(a[0]+t*dx-p.e, a[1]+t*dy-p.n) <= p.radius_m:
                return False
        return True

    def _graph(self, start, goal):
        nodes = self.world.nodes

        def nearest(point):
            # An outdoor click must not attach to a closer waypoint upstairs.
            candidates = (k for k, xyz in nodes.items() if (xyz[2] > .85) == (point[2] > .85))
            return min(candidates, key=lambda k: math.dist(point, nodes[k]))

        src, dst = nearest(start), nearest(goal)
        queue = [(0, src)]
        costs, parent = {src: 0}, {}
        while queue:
            cost, node = heapq.heappop(queue)
            if cost != costs[node]:
                continue
            if node == dst:
                route = [nodes[node]]
                while node != src:
                    node = parent[node]
                    route.append(nodes[node])
                route.reverse()
                # A robot already partway down an edge must not walk back to its start.
                if len(route) > 1 and math.isclose(
                    math.dist(start, route[0]) + math.dist(start, route[1]),
                    math.dist(route[0], route[1]), abs_tol=.05
                ):
                    route.pop(0)
                if math.dist(start, route[0]) > 1e-6:
                    route.insert(0, start)
                if route[-1] != goal:
                    route.append(goal)
                if any(not self._unpatched(a, b) for a, b in zip(route, route[1:])):
                    raise NoRoute("graph connector blocked")
                return route
            for other, length in self.adj[node].items():
                new = cost + length
                if new < costs.get(other, math.inf) and self._unpatched(nodes[node], nodes[other]):
                    costs[other], parent[other] = new, node
                    heapq.heappush(queue, (new, other))
        raise NoRoute("no waypoint route")

    def verified_segment(self, start, end):
        if max(start[2], end[2]) <= .85:
            return self.visible(start, end)
        # Upstairs the BVH is for the floor below. Only follow a surveyed
        # segment, including a partial segment when replanning mid-stride.
        for name, neighbours in self.adj.items():
            a = self.world.nodes[name]
            for other in neighbours:
                b = self.world.nodes[other]
                if end != b:
                    continue
                if math.dist(a, start) + math.dist(start, b) <= math.dist(a, b) + .05:
                    return True
        return False

    def plan(self, start, goal):
        a = start.xyz if isinstance(start, Pose) else tuple(start)
        b = goal.xyz if isinstance(goal, Pose) else tuple(goal)
        for p in (a, b):
            self.world.require_inside(*p[:2])
        if max(a[2], b[2]) > .85:
            return self._graph(a, self.snap(b) if b[2] <= .85 else b)
        return self._ground(a, b)


def next_action(current_pose, path_enu, max_step_m=2.5, max_yaw_rad=.75, goal_tol_m=.85):
    """Follow just the first verified segment. Never cut across a bend."""
    p, path = current_pose, list(path_enu)
    cmd = ActionCommand("stop", twin_pose=p, path_preview_enu=path, reason="no path")
    if not path:
        return cmd
    points = [p.xyz] + path
    cmd.remaining_m = sum(math.dist(a, b) for a, b in zip(points, points[1:]))
    if cmd.remaining_m <= goal_tol_m:
        cmd.action, cmd.reason = "arrived", "within goal tolerance"
        return cmd
    target = next(q for q in path if math.dist(q, p.xyz) > 1e-6)
    de, dn = target[0]-p.x, target[1]-p.y
    distance = math.hypot(de, dn)
    if distance < 1e-6 or abs(target[2]-p.z) > .85:
        cmd.reason = "vertical transition requires operator"
        return cmd
    scale = min(1, max_step_m / distance)
    c, s = math.cos(p.yaw), math.sin(p.yaw)
    cmd.dx, cmd.dy = scale*(c*de + s*dn), scale*(-s*de + c*dn)
    cmd.dtheta = max(-max_yaw_rad, min(max_yaw_rad, wrap(math.atan2(dn, de)-p.yaw)))
    cmd.step_m = min(distance, max_step_m)
    cmd.action, cmd.reason = "move_to", "follow path"
    return cmd
