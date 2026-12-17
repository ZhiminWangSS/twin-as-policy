"""Offline HTTP missions. Errors compare the reported ENU pose to simulated truth."""
import argparse
import base64
import hashlib
import json
import math
import os
import time
from contextlib import ExitStack
from dataclasses import asdict
from http.client import parse_headers
from pathlib import Path

from .go2_thin_client import connect, request
from .mock_go2_loop import advance, demo_jpeg, local_service
from .policy import Policy
from .protocol import Pose

SCENARIOS = {
    "indoor_3f_any2any": ("lab", "lift landing"),
    "outdoor_campus_any2any": ("Go2", "gate view"),
    "dual_rate_drift_recovery": ("lab", "lift landing"),
    "dynamic_obstacle_reroute": ("Go2", "rotary"),
    "estop_resume_and_ws_stream": ("Go2", "rotary"),
}


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


class Client:
    def __init__(self, url, connect):
        self.url, self.factory = url, connect

    def connect(self, url):
        conn = self.factory(url)
        # A Codex bootstrap may need 60 s plus planning, even on a socket pair.
        conn.timeout = 90
        if conn.sock is not None:
            conn.sock.settimeout(conn.timeout)
        return conn

    def post(self, name, **body):
        return request(self.url, "/api/"+name, json.dumps(body).encode(),
                       {"Content-Type": "application/json"}, self.connect)

    def step(self, jpeg, odom):
        headers = {"Content-Type": "image/jpeg",
                   "X-Odom": json.dumps(dict(asdict(odom), stamp=time.monotonic()))}
        return request(self.url, "/api/step", jpeg, headers, self.connect)

    def subscribe(self, stack):
        conn = self.connect(self.url)
        stack.callback(conn.close)
        if conn.sock is None:
            conn.connect()
        sock = conn.sock
        sock.settimeout(4)
        stream = stack.enter_context(sock.makefile("rb"))
        key = base64.b64encode(os.urandom(16))
        sock.sendall(b"GET /go2_odom HTTP/1.1\r\nHost: localhost\r\nUpgrade: websocket\r\n"
                     b"Connection: Upgrade\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: "
                     + key + b"\r\n\r\n")
        check(stream.readline().split()[1] == b"101", "WS upgrade failed")
        headers = parse_headers(stream)
        digest = hashlib.sha1(key+b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest()
        check(headers["Sec-WebSocket-Accept"] == base64.b64encode(digest).decode()
              and headers["Upgrade"].lower() == "websocket"
              and headers["Connection"].lower() == "upgrade", "invalid WS handshake")
        stack.callback(sock.sendall, b"\x88\x80"+os.urandom(4))

        def receive():
            opcode, size = stream.read(2)
            check(opcode == 129 and size <= 126, "invalid WS pose frame")
            if size == 126:
                size = int.from_bytes(stream.read(2), "big")
            return json.loads(stream.read(size))
        return receive


def _mission(name, result, jpeg):
    start, goal = SCENARIOS[name]
    drift = name == "dual_rate_drift_recovery"
    dynamic = name == "dynamic_obstacle_reroute"
    simulated_s = 0.
    policy = Policy(start=start, reloc_interval_m=3., clock=lambda: simulated_s)
    pose = odom = policy.initial
    target = policy.world.nodes[goal]
    with ExitStack() as stack:
        api = Client(*stack.enter_context(local_service(policy)))
        result["transport"] = "TCP" if api.factory is connect else "socketpair"
        receive = api.subscribe(stack) if name == "estop_resume_and_ws_stream" else None
        api.post("goal", node=goal)
        for i in range(120):
            policy.reloc.ground_truth = pose
            if receive and i == 3:
                check(api.post("stop")["stopped"], "stop rejected")
                check(api.step(jpeg, odom)["action"] == "stop", "stop ignored")
                result["steps"] += 1
                check(not api.post("resume")["stopped"], "resume rejected")
            cmd = api.step(jpeg, odom)
            result["steps"] += 1
            result["fixes"] += int(cmd["relocalized"])
            check(cmd["action"] != "stop", cmd["reason"])
            if receive:
                packet = receive()
                lng, lat = policy.world.enu_to_gcj(pose.x, pose.y)
                for k, v in dict(asdict(pose), lng=lng, lat=lat).items():
                    check(math.isclose(packet[k], v, abs_tol=1e-8), "WS mismatch "+k)
            error = math.dist(Pose(**cmd["twin_pose"]).xyz, pose.xyz)
            result["peak_m"] = max(result["peak_m"], error)
            result["final_m"] = error
            if cmd["action"] == "arrived":
                result["goal_m"] = math.dist(pose.xyz, target)
                check(result["goal_m"] <= (.05 if start == "lab" else .85), "false arrival")
                if drift:
                    result["raw_drift_m"] = math.dist(odom.xyz, pose.xyz)
                    check(result["raw_drift_m"] >= 3 and result["fixes"] > 2
                          and result["peak_m"] > .1, "insufficient drift or corrections")
                if dynamic:
                    check(api.post("clear_patches")["patches"] == 0 and
                          policy.world.effective_grid() == policy.world.base_grid, "clear failed")
                return
            path = cmd["path_preview_enu"]
            if i == 0 and goal != "rotary":
                check(len(path) > 2 and not policy.planner.visible(pose.xyz, target), "missing bend")
            if dynamic and i == 2:
                a, b = path[:2]
                x, y = [(u+v)/2 for u, v in zip(a[:2], b[:2])]
                check(api.post("patch_obstacle", e=x, n=y, radius_m=.65, label="cart")["patches"] == 1,
                      "patch rejected")
                cmd = api.step(jpeg, odom)
                result["steps"] += 1
                reroute = cmd["path_preview_enu"]
                check(not policy.planner.visible(a, b) and reroute != path and
                      all(policy.planner.visible(p, q) for p, q in zip(reroute, reroute[1:])),
                      "no safe reroute")
            check(cmd["action"] == "move_to" and 0 < cmd["step_m"] <= 2.5, "invalid command")
            if drift:
                # Simulated actuator executes at most 1.6 m per odometry sample.
                scale = min(1., 1.6/cmd["step_m"])
                cmd = dict(cmd, dx=cmd["dx"]*scale, dy=cmd["dy"]*scale)
            nxt = advance(pose, cmd)
            check(policy.planner.verified_segment(pose.xyz, nxt.xyz), f"blocked motion {i} {pose} -> {nxt}")
            result["distance_m"] += math.dist(pose.xyz, nxt.xyz)
            if drift:
                # Integrate the same body motion in the drifting odometry frame.
                o = advance(odom, cmd)
                odom = Pose(o.x+.12, o.y+.12, o.z, o.yaw+.03)
                # Slow inspection at corners and docking also exercises the
                # normal 10 s time trigger, independent of the 3 m trigger.
                simulated_s += 10 if math.dist(path[1], pose.xyz) < 4 else 2
            else:
                odom = nxt
            pose = nxt
        raise RuntimeError("step budget exceeded")


def run():
    jpeg = demo_jpeg()
    rows = []
    for name in SCENARIOS:
        row = dict(scenario=name, steps=0, distance_m=0., fixes=0, peak_m=0., final_m=0., passed=False)
        start = time.perf_counter()
        try:
            _mission(name, row, jpeg)
            row["passed"] = True
        except Exception as exc:
            row["error"] = str(exc)
        row["elapsed_ms"] = round(1000*(time.perf_counter()-start))
        rows.append(row)
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args(argv)
    rows = run()
    print("HTTP + WebSocket over", rows[0].get("transport", "unknown"))
    print("scenario                    steps  dist_m fixes  peak_m final_m     ms  result")
    for r in rows:
        print("{scenario:28}{steps:5} {distance_m:7.2f} {fixes:5} {peak_m:7.3f} {final_m:7.3f} "
              "{elapsed_ms:6}".format(**r), "PASS" if r["passed"] else "FAIL "+r["error"])
    if args.json_out:
        args.json_out.write_text(json.dumps(rows, indent=2))
    return int(any(not r["passed"] for r in rows))


if __name__ == "__main__":
    raise SystemExit(main())
