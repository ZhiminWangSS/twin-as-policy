"""Run a real HTTP mission against a temporary or already running mock TAP policy."""
import argparse
import json
import math
import socket
import threading
import time
from contextlib import contextmanager
from dataclasses import asdict
from io import BytesIO

from PIL import Image

from .go2_thin_client import DEFAULT_SERVER, connect, request
from .policy import Policy
from .protocol import Pose, wrap
from .server import Server
from .world import CAMPUS, World


def demo_jpeg():
    out = BytesIO()
    with Image.open(CAMPUS / "render_go2_pov.png") as image:
        image.thumbnail((800, 450))
        image.convert("RGB").save(out, "JPEG", quality=88)
    return out.getvalue()


@contextmanager
def local_service(policy):
    """Prefer real TCP. Restricted test runners may only allow connected pairs."""
    server = Server(("127.0.0.1", 0), policy, bind_and_activate=False)
    with server:
        try:
            server.server_bind()
            server.server_activate()
        except PermissionError:
            def pair(url):
                conn = connect(url)
                conn.sock, peer = socket.socketpair()
                conn.sock.settimeout(10)
                server.process_request(peer, ("127.0.0.1", 0))
                return conn
            yield DEFAULT_SERVER, pair
            return
        thread = threading.Thread(target=server.serve_forever, args=(.05,), daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}", connect
        finally:
            server.shutdown()
            thread.join()


def advance(pose, cmd):
    c, s = math.cos(pose.yaw), math.sin(pose.yaw)
    return Pose(pose.x+c*cmd["dx"]-s*cmd["dy"], pose.y+s*cmd["dx"]+c*cmd["dy"],
                pose.z, wrap(pose.yaw+cmd["dtheta"]))


def mission(url, connection, policy, goal, steps, pure=False, interval=0):
    def api(path, data=None, headers=None):
        return request(url, path, data, headers, connection)

    if api("/health")["reloc"] != "mock":
        raise ValueError("demo requires a mock policy")
    world = policy.world if policy else World()
    start = world.nodes["Go2"]
    pose = Pose(*start, 0.)
    jpeg = demo_jpeg()
    api("/api/goal", json.dumps(goal).encode(), {"Content-Type": "application/json"})
    for i in range(steps):
        headers = {"Content-Type": "image/jpeg", "X-Frame-Source": "render_go2_pov"}
        if pure:
            policy.reloc.ground_truth = pose
        else:
            odom = dict(asdict(pose), stamp=time.monotonic())
            headers["X-Odom"] = json.dumps(odom)
        cmd = api("/api/step", jpeg, headers)
        event = "relocalized" if cmd["relocalized"] else "odometry"
        if cmd["action"] != "move_to":
            print(f"{i+1:02} {event} {cmd['action']} ({cmd['reason']})")
            return cmd["action"] == "arrived"
        print(f"{i+1:02} {event} move_to({cmd['dx']:.3f}, {cmd['dy']:.3f}, "
              f"{cmd['dtheta']:.3f}) remaining={cmd['remaining_m']:.2f} m")
        pose = advance(pose, cmd)
        time.sleep(interval)
    print("Step budget exhausted before arrival")
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--steps", type=int, default=8)
    parser.add_argument("--server", help="fresh mock server with default Go2 start")
    parser.add_argument("--pure-image", action="store_true")
    parser.add_argument("--goal", help="named waypoint (default: a short plaza walk)")
    parser.add_argument("--interval", type=float, default=0.)
    args = parser.parse_args()
    goal = {"node": args.goal} if args.goal else {"x": -1., "y": 45., "z": 0.}
    if args.server:
        if args.pure_image:
            parser.error("synthetic visual ground truth requires an in-process mock")
        ok = mission(args.server, connect, None, goal, args.steps, interval=args.interval)
    else:
        policy = Policy()
        with local_service(policy) as (url, connection):
            if connection is not connect:
                print("Loopback bind denied. Serving HTTP and WS over local socket pairs.")
            ok = mission(url, connection, policy, goal, args.steps, args.pure_image, args.interval)
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
