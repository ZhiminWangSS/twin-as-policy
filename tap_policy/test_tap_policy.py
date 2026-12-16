"""Offline tests use real campus files and the HTTP/WS service, never a robot."""
import base64
import io
import json
import math
import os
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import asdict
from pathlib import Path
from unittest.mock import Mock, patch

from tap_policy import go2_thin_client as client
from tap_policy.mock_go2_loop import advance, demo_jpeg, local_service
from tap_policy.planner import NoRoute, Planner, next_action
from tap_policy.policy import Policy
from tap_policy.protocol import GoalRequest, ObstaclePatch, OdomSample, Pose
from tap_policy.relocalizer import GptAstraRelocalizer, MockRelocalizer, RelocError
from tap_policy.world import World


class CampusTests(unittest.TestCase):
    def setUp(self):
        self.w = World()
        self.planner = Planner(self.w)

    def test_projection_and_goals(self):
        w = self.w
        lon, lat = w.enu_to_gcj(0, 0)
        self.assertAlmostEqual(lon, 113.9471, places=10)
        self.assertAlmostEqual(lat, 22.553, places=10)
        for p in w.nodes.values():
            gcj = w.enu_to_gcj(*p[:2])
            self.assertLess(math.dist(p[:2], w.gcj_to_enu(*gcj)), 1e-4)
        self.assertEqual(GoalRequest(node="lab").resolve(w), w.nodes["lab"])
        with self.assertRaises(ValueError):
            GoalRequest.parse({"x": 0, "y": 0, "node": "lab"})

    def test_rotated_anchor(self):
        origin = Pose(10, 20, 8, math.pi/2+.4)
        self.w.update_anchor(origin, OdomSample(2, 3, 1, .4, 1))
        p = self.w.apply_odom(OdomSample(4, 2, 1.2, .5, 2))
        self.assertLess(math.dist(p.xyz, (11, 22, 8.2)), 1e-10)
        self.assertAlmostEqual(p.yaw, origin.yaw + .1)

    def test_lawn_snap_and_ring(self):
        w, planner = self.w, self.planner
        self.assertEqual((w.width, w.height, len(w.base_grid)), (353, 353, 353**2))
        e, n, z = w.navigation["landmarks_m"]["roundabout"]
        self.assertFalse(planner.walkable(*w.cell(e, n)))
        a, b = (e-19, n, z), (e+19, n, z)
        snapped = planner.plan(a, (e, n, z))[-1]
        self.assertTrue(planner.walkable(*w.cell(*snapped[:2])))
        self.assertGreater(math.dist(snapped, (e, n, z)), 15)
        path = planner.plan(a, b)
        self.assertGreater(len(path), 2)
        for a, b in zip(path, path[1:]):
            self.assertTrue(planner.visible(a, b))
            for i in range(101):
                x, y = (u + (v-u)*i/100 for u, v in zip(a[:2], b[:2]))
                gx, gy = w.cell(x, y)
                self.assertEqual(w.base_grid[gy*w.width+gx], 0)
                self.assertGreater(math.hypot(x-e, y-n), 15.)

    def test_corner_and_curb(self):
        w = self.w
        grid = w.effective_grid()
        grid[:] = bytes([2])*len(grid)
        grid[0] = grid[w.width+1] = 0
        a, b = (*w.center(0, 0), 0), (*w.center(1, 1), 0)
        self.assertFalse(self.planner.visible(a, b))
        with self.assertRaises(NoRoute):
            self.planner.plan(a, b)
        grid[1] = grid[w.width] = 1
        self.assertFalse(self.planner.visible(a, b))
        self.assertTrue(Planner(w, allow_stairs=True).visible(a, b))

    def test_floors_and_lift_handoff(self):
        nodes = self.w.nodes
        self.assertEqual((len(nodes), len(self.w.navigation["edges"])), (124, 130))
        path = self.planner.plan(nodes["lab"], nodes["gate view"])
        self.assertEqual((path[0], path[-1]), (nodes["lab"], nodes["gate view"]))
        k = path.index(nodes["cab 3"])
        self.assertEqual(path[k+1], nodes["cab 1"])
        self.assertEqual(self.planner.plan(path[-1], path[0]), path[::-1])
        self.assertEqual(next_action(Pose(*path[k], 0), path[k:]).action, "stop")
        edges = {frozenset([nodes[e["start"]], nodes[e["end"]]])
                 for e in self.w.navigation["edges"]}
        # Only the inter-floor and disconnected lobby portions use graph edges.
        m = path.index(nodes["mat"])
        self.assertTrue(all(frozenset((a, b)) in edges for a, b in zip(path[k:m], path[k+1:m+1])))
        for a, b in zip(path[:k], path[1:k+1]):
            self.assertTrue(self.planner.indoor_router.visible(a, b))
        for a, b in zip(path[m:], path[m+1:]):
            self.assertTrue(self.planner.visible(a, b))
        self.assertTrue(any(p not in nodes.values() for p in path[:k]))
        self.assertTrue(any(p not in nodes.values() for p in path[m:]))
        graph = self.planner._graph(path[0], path[-1])
        self.assertTrue(all(frozenset((a, b)) in edges for a, b in zip(graph, graph[1:])))

    def test_floor_grid_frame_and_clearance(self):
        f = self.w.floor
        self.assertEqual((f.width, f.height, f.res, f.radius), (780, 1200, .05, .45))
        self.assertLess(math.dist(f.local(*self.w.nodes["lab"][:2]), (-.12, 7.371)), .00001)
        self.assertAlmostEqual(math.dist(f.center(250, 735), f.center(251, 735)), .05)
        self.assertEqual(f.cell(*f.center(250, 735)), (250, 735))
        for kind in range(4):
            j, i = divmod(f.grid.index(kind), f.width)
            blocked = (*f.center(i, j), f.z)
            for a, b in [(blocked, self.w.nodes["lab"]), (self.w.nodes["lab"], blocked)]:
                with self.assertRaises(NoRoute):
                    self.planner.plan(a, b)
        # Known conflict also covered by TwinBridge/test/official.test.mjs
        i, j = f.cell(*f.world(2.84, 5.12))
        self.assertEqual(f.grid[j*f.width+i], 3)
        self.assertFalse(Planner(self.w, True).indoor_router.walkable(i, j))

    def test_3f_any_point_avoids_desks(self):
        f = self.w.floor
        a = (*f.world(.11, 7.30), f.z)
        b = (*f.world(4.011, 4.014), f.z)
        self.assertFalse(self.planner.verified_segment(a, b))
        path = self.planner.plan(a, b)
        self.assertEqual((path[0], path[-1]), (a, b))
        self.assertGreater(len(path), 2)
        for p, q in zip(path, path[1:]):
            self.assertTrue(self.planner.visible(p, q))
            self.assertTrue(self.planner.verified_segment(p, q))
            steps = math.ceil(math.dist(p, q)/.005)
            for k in range(steps+1):
                i, j = f.cell(*(x+(y-x)*k/steps for x, y in zip(p[:2], q[:2])))
                self.assertGreaterEqual(f.base_grid[j*f.width+i], 4)
        for p in path[1:-1]:
            self.assertEqual(p[:2], f.center(*f.cell(*p[:2])))
        # Preserve sub-cell clicks and the exact z > 4.5 layer boundary.
        c = (b[0]+.005, b[1], b[2])
        self.assertEqual(self.planner.plan(b, c), [b, c])
        d, e = [(*pt[:2], 4.501) for pt in (a, b)]
        self.assertEqual(len(self.planner.plan(d, e)), len(path))

    def test_3f_patch_and_corner(self):
        f = self.w.floor
        a, b = self.w.nodes["lab"], self.w.nodes["desks"]
        self.assertEqual(self.planner.plan(a, b), [a, b])
        self.w.patch_obstacle(*f.world(2.3, 7.37), .08)
        self.assertFalse(self.planner.verified_segment(a, b))
        self.w.clear_patches()
        self.assertEqual(self.planner.plan(a, b), [a, b])
        f.grid[:] = bytes(len(f.grid))
        f.grid[0] = f.grid[f.width+1] = 4
        a, b = [(*f.center(k,k), f.z) for k in (0, 1)]
        self.assertFalse(self.planner.verified_segment(a, b))
        with self.assertRaises(NoRoute):
            self.planner.plan(a, b)

    def test_3f_stair_transfer(self):
        n = self.w.nodes
        path = Planner(self.w, True).plan(n["stair top"], n["stair foot"])
        self.assertEqual(path[1:-1], [n[f"spiral {i:02}"] for i in range(1, 57)])

    def test_3f_policy_follows_verified_bend(self):
        policy = Policy(start="lab")
        self.addCleanup(policy.worker.shutdown)
        f = policy.world.floor
        policy.goal = (*f.world(4.011, 4.014), f.z)
        cmd = policy.step(b"jpeg")
        self.assertEqual(cmd.action, "move_to")
        self.assertTrue(policy.planner.verified_segment(*cmd.path_preview_enu[:2]))
        x, y, z = policy.world.nodes["lab"]
        policy.goal = (x+.12, y, z)
        self.assertEqual(policy.step(b"jpeg").action, "move_to")
        policy.goal = (*f.world(2.84, 5.12), f.z)
        self.assertEqual(policy.step(b"jpeg").action, "stop")

    def test_conflicting_graph_segment_stops(self):
        p = Policy(start="mat")
        self.addCleanup(p.worker.shutdown)
        p.goal = p.world.nodes["lab"]
        cmd = p.step(b"jpeg")
        self.assertEqual(cmd.action, "stop")
        self.assertEqual(cmd.reason, "unverified graph segment")
        self.assertEqual(cmd.path_preview_enu[1], p.world.nodes["fork"])
        self.assertFalse(p.planner.visible(*cmd.path_preview_enu[:2]))
        self.assertEqual(cmd.step_m, 0)
        p.reloc.ground_truth = Pose(0, 0, 8.82, 0)
        self.assertEqual(p.step(b"jpeg").action, "stop")

    def test_body_step_and_bend(self):
        p = Pose(0, 0, 0, math.pi/2)
        cmd = next_action(p, [p.xyz, (1, 0, 0), (1, 10, 0)])
        self.assertAlmostEqual(cmd.dx, 0.)
        self.assertAlmostEqual(cmd.dy, -1.)
        self.assertEqual(cmd.dtheta, -.75)
        self.assertEqual(cmd.remaining_m, 11.)
        self.assertEqual(next_action(p, [p.xyz, (0, .8, 0)]).action, "arrived")


class FixTests(unittest.TestCase):
    def test_mock_patch_time_and_reset(self):
        p = Policy(MockRelocalizer(obstacle_patch=ObstaclePatch(7, 45, .65)))
        self.addCleanup(p.worker.shutdown)
        p.goal = (-1, 45, 0)
        def sample(t):
            return p.step(b"jpeg", OdomSample(0, 0, 0, 0, t))
        with patch("tap_policy.policy.time.monotonic", side_effect=[10, 11, 21, 22]):
            self.assertTrue(sample(1).relocalized)
            self.assertFalse(sample(2).relocalized)
            self.assertTrue(sample(3).relocalized)
            self.assertEqual(sample(3).action, "stop")
        self.assertEqual(len(p.world.patches), 1)
        self.assertIsNone(p.world.W_T_O)

    def test_async_refresh_uses_exposure_odom(self):
        reloc = MockRelocalizer()
        reloc.background_refresh = True
        p = Policy(reloc, reloc_interval_m=2)
        self.addCleanup(p.worker.shutdown)
        p.goal = (-1, 45, 0)
        def sample(x):
            return p.step(b"jpeg", OdomSample(x, 0, 0, 0, -x))
        self.assertTrue(sample(0).relocalized)
        reloc.ground_truth = Pose(11, 45, 0, 0)
        self.assertFalse(sample(-2).relocalized)
        p.pending[0].result(timeout=2)
        cmd = sample(-3)
        self.assertTrue(cmd.relocalized)
        self.assertAlmostEqual(cmd.twin_pose.x, 10)

    def test_gpt_request_and_strict_result(self):
        with patch.dict(os.environ, OPENAI_API_KEY=""):
            with self.assertRaisesRegex(RelocError, "OPENAI_API_KEY"):
                GptAstraRelocalizer()
        with patch.dict(os.environ, OPENAI_API_KEY="test"):
            reloc = GptAstraRelocalizer()
        w = World()
        hint = Pose(*w.nodes["Go2"], 0)
        fix = dict(asdict(hint), confidence=.9, note="ok",
                   obstacle_patches=[dict(e=7, n=45, radius_m=1, label="cart")])
        def response():
            obj = {"status": "completed", "output": [{"type": "message", "content": [
                {"type": "output_text", "text": json.dumps(fix)}]}]}
            return io.BytesIO(json.dumps(obj).encode())
        with patch("urllib.request.urlopen", return_value=response()) as send:
            result = reloc.relocalize(b"abc", hint, w)
            self.assertEqual(result.obstacle_patches[0].label, "cart")
            req = json.loads(send.call_args.args[0].data)
            self.assertTrue(req["text"]["format"]["strict"])
            content = req["input"][0]["content"]
            self.assertIn("roundabout", content[0]["text"])
            self.assertEqual(content[1]["image_url"], "data:image/jpeg;base64,YWJj")
        fix["confidence"] = float("nan")
        with patch("urllib.request.urlopen", return_value=response()):
            with self.assertRaises(RelocError):
                reloc.relocalize(b"abc", hint, w)


class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jpeg = demo_jpeg()

    def setUp(self):
        self.p = Policy()
        service = local_service(self.p)
        self.url, self.connect = service.__enter__()
        self.addCleanup(service.__exit__, None, None, None)
        if self.connect is not client.connect and not getattr(HTTPTests, "reported", False):
            print("Loopback bind denied. Using local socket pairs for HTTP and WS tests.", file=sys.stderr)
            HTTPTests.reported = True

    def api(self, path, data=None, headers=None):
        if isinstance(data, dict):
            headers = {"Content-Type": "application/json"}
            data = json.dumps(data).encode()
        return client.request(self.url, path, data, headers, self.connect)

    def test_console_cors_is_limited_to_goals_and_camera(self):
        local = "http://127.0.0.1:8000"
        def browser(method, path, origin=local):
            conn = self.connect(self.url)
            self.addCleanup(conn.close)
            conn.request(method, path, b'{"node":"lab"}' if method == "POST" else None,
                         {"Origin": origin, "Content-Type": "application/json",
                          "Access-Control-Request-Method": "POST", "Sec-Fetch-Site": "cross-site"})
            response = conn.getresponse()
            response.read()
            return response.status, response.getheader("Access-Control-Allow-Origin")
        self.assertEqual(browser("OPTIONS", "/api/goal"), (200, local))
        self.assertEqual(browser("POST", "/api/goal"), (200, local))
        self.assertEqual(self.p.goal, self.p.world.nodes["lab"])
        self.assertEqual(browser("GET", "/api/latest.jpg"), (404, local))
        self.p.world.latest_jpeg = self.jpeg
        self.assertEqual(browser("GET", "/api/latest.jpg"), (200, local))
        self.assertEqual(browser("POST", "/api/stop"), (403, None))
        self.assertEqual(browser("POST", "/api/goal", "https://example.org"), (403, None))
        self.assertEqual(browser("POST", "/api/goal", "https://zhiminwangss.github.io"), (403, None))

    def websocket(self):
        conn = self.connect(self.url)
        if conn.sock is None:
            conn.connect()
        self.addCleanup(conn.close)
        sock = conn.sock
        sock.settimeout(3)
        stream = sock.makefile("rb")
        self.addCleanup(stream.close)
        sock.sendall(b"GET /go2_odom HTTP/1.1\r\nHost: localhost\r\nUpgrade: websocket\r\n"
                     b"Connection: Upgrade\r\nOrigin: http://127.0.0.1:8000\r\n"
                     b"Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n")
        self.assertIn(b"101", stream.readline())
        headers = []
        while True:
            line = stream.readline()
            self.assertTrue(line, "incomplete WebSocket handshake")
            if line == b"\r\n":
                break
            headers.append(line)
        self.assertIn(b"Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=\r\n", headers)
        sock.sendall(b"\x89\x81abcd" + bytes([ord("x") ^ ord("a")]))
        self.assertEqual(stream.read(3), b"\x8a\x01x")
        def receive():
            code, size = stream.read(2)
            self.assertEqual(code, 129)
            if size == 126:
                size, = struct.unpack("!H", stream.read(2))
            return json.loads(stream.read(size))
        return receive

    def loop(self, dual):
        receive = self.websocket()
        self.assertTrue(self.api("/health")["ok"])
        lon, lat = self.p.world.enu_to_gcj(-1, 45)
        self.api("/api/goal", {"lng": lon, "lat": lat, "z": 0})
        pose = self.p.initial
        events = []
        for i in range(8):
            data = {"image_b64": base64.b64encode(self.jpeg).decode(), "frame_source": "pano"}
            if dual:
                data["odom"] = dict(asdict(pose), stamp=i)
            else:
                self.p.reloc.ground_truth = pose
            cmd = self.api("/api/step", data)
            self.assertEqual(cmd["mode"], "dual_rate" if dual else "pure_image")
            msg = receive()
            self.assertEqual(msg, {**cmd["twin_pose"], **cmd["gcj02"]})
            self.assertAlmostEqual(msg["x"], pose.x)
            self.assertAlmostEqual(msg["y"], pose.y)
            events.append(cmd["relocalized"])
            if cmd["action"] == "arrived":
                break
            self.assertEqual(cmd["action"], "move_to")
            self.assertLessEqual(math.hypot(cmd["dx"], cmd["dy"]), 2.5000001)
            self.assertLessEqual(abs(cmd["dtheta"]), .75)
            pose = advance(pose, cmd)
        self.assertEqual(cmd["action"], "arrived")
        self.assertGreater(sum(events), 1)
        self.assertEqual(all(events), not dual)
        self.assertEqual(self.api("/api/latest.jpg"), self.jpeg)
        self.assertTrue(self.api("/api/stop", b"")["stopped"])
        self.assertEqual(self.api("/api/step", data)["action"], "stop")
        self.assertFalse(self.api("/api/resume", b"")["stopped"])
        self.assertTrue(self.api("/api/step", data)["relocalized"])

    def test_pure_image_ws_mission(self):
        self.loop(False)

    def test_dual_rate_ws_mission(self):
        self.loop(True)

    def test_dynamic_reroute_and_clear(self):
        self.api("/api/goal", {"x": -1, "y": 45})
        def step():
            return self.api("/api/step", self.jpeg, {"Content-Type": "image/jpeg"})
        first = step()
        self.api("/api/patch_obstacle", dict(e=7, n=45, radius_m=.65, label="cart"))
        new = step()
        self.assertEqual(new["action"], "move_to")
        self.assertNotEqual(new["dy"], first["dy"])
        self.assertGreater(new["remaining_m"], first["remaining_m"])
        path = new["path_preview_enu"]
        self.assertTrue(all(self.p.planner.visible(a,b) for a,b in zip(path,path[1:])))
        self.api("/api/clear_patches", b"")
        self.assertEqual(first["path_preview_enu"], step()["path_preview_enu"])
        self.assertEqual(self.p.world.effective_grid(), self.p.world.base_grid)

    def test_multipart_and_bad_requests(self):
        self.api("/api/goal", {"node": "gate view"})
        body = (b'--frame\r\nContent-Disposition: form-data; name="image"; filename="front.jpg"\r\n'
                b'Content-Type: image/jpeg\r\n\r\n' + self.jpeg + b"\r\n--frame--\r\n")
        headers = {"Content-Type": "multipart/form-data; boundary=frame",
                   "X-Odom": json.dumps(dict(x=0, y=0, z=0, yaw=1, stamp=1))}
        self.assertEqual(self.api("/api/step", body, headers)["mode"], "dual_rate")
        self.assertEqual(self.api("/api/latest.jpg"), self.jpeg)
        for path, data in [("step", {"image_b64": "bad"}), ("goal", {"node": "unknown"}),
                           ("goal", {"x": float("nan"), "y": 0}),
                           ("patch_obstacle", dict(e=1,n=2,radius_m=-1))]:
            with self.assertRaisesRegex(RuntimeError, "HTTP 400"):
                self.api("/api/"+path, data)

    def test_stop_interrupts_bootstrap(self):
        started, finish = threading.Event(), threading.Event()
        original = self.p.reloc.relocalize
        def blocking(*args):
            started.set()
            finish.wait(3)
            return original(*args)
        self.p.reloc.relocalize = blocking
        self.api("/api/goal", {"node": "gate view"})
        results = []
        thread = threading.Thread(target=lambda: results.append(
            self.api("/api/step", self.jpeg, {"Content-Type": "image/jpeg"})))
        thread.start()
        try:
            self.assertTrue(started.wait(2))
            self.api("/api/stop", b"")
        finally:
            finish.set()
            thread.join(3)
        self.assertEqual(results[0]["action"], "stop")
        self.assertFalse(self.p.world.history)

    def test_thin_client(self):
        self.api("/api/goal", {"node": "gate view"})
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "pano.jpg"
            image.write_bytes(self.jpeg)
            args = ["--server", self.url, "--image-path", str(image), "--dry-run", "--steps", "1"]
            command = [sys.executable, "-S", client.__file__]
            if self.connect is client.connect:
                output = subprocess.check_output(command + args, text=True, timeout=10)
            else:
                subprocess.check_call(command + ["--help"], stdout=subprocess.DEVNULL)
                with redirect_stdout(io.StringIO()) as buf:
                    client.main(args, self.connect)
                output = buf.getvalue()
            self.assertIn("dry-run pure_image move_to(", output)
            self.assertEqual(self.api("/api/latest.jpg"), self.jpeg)
            with patch.object(Path, "read_bytes", side_effect=KeyboardInterrupt), redirect_stderr(io.StringIO()):
                client.main(args, self.connect)
            self.assertTrue(self.api("/health")["stopped"])

    def test_live_handoff_with_fake_adapter(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "front.jpg"
            image.write_bytes(self.jpeg)
            args = ["--server", self.url, "--image-path", str(image), "--steps", "1",
                    "--live", "--executor", "fake_operator"]
            with self.assertRaisesRegex(RuntimeError, "synthetic"):
                client.main(args, self.connect)
            adapter = Mock()
            adapter.move_to.return_value = True
            health = {"reloc": "gpt", "stopped": False}
            move = dict(action="move_to", mode="pure_image", dx=6, dy=8, dtheta=2)
            with patch.dict(sys.modules, fake_operator=adapter), redirect_stdout(io.StringIO()):
                with patch.object(client, "request", side_effect=[health, move, health]):
                    client.main(args)
            adapter.move_to.assert_called_once_with(1.5, 2., .75)
            adapter.stop.assert_called_once_with()

    def test_bridge_odom_and_clamps(self):
        corrected = dict(x=1, y=2, z=3, yaw=.1, stamp=42)
        payload = dict(x=8, leveled_body=dict(corrected, latency=30), level_current=True)
        with patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(payload).encode())):
            self.assertEqual(client.read_odom("http://127.0.0.1:8765/api/odom"), corrected)
        x, y, yaw = client.bounded(dict(dx=6, dy=8, dtheta=-3))
        self.assertEqual((x, y, yaw), (1.5, 2., -.75))
        with self.assertRaises(ValueError):
            client.bounded(dict(dx=float("inf"), dy=0, dtheta=0))


if __name__ == "__main__":
    unittest.main()
