"""Copy this file alone to Go2. Only a configured site adapter can actuate."""
import argparse
import http.client
import importlib
import json
import math
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

DEFAULT_SERVER = "http://127.0.0.1:8780"


def connect(url):
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.path.strip("/"):
        raise ValueError("expected a server URL without a path")
    kind = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    return kind(parts.hostname, parts.port, timeout=70)


def request(server, path, data=None, headers=None, connection=connect):
    conn = connection(server)
    try:
        conn.request("GET" if data is None else "POST", path, data, headers or {})
        response = conn.getresponse()
        body = response.read()
        if response.status != 200:
            raise RuntimeError(f"{path}: HTTP {response.status}: {body[:256]!r}")
        return body if path.endswith(".jpg") else json.loads(body)
    finally:
        conn.close()


def read_odom(url):
    with urllib.request.urlopen(url, timeout=10) as response:
        obj = json.load(response)
    if obj.get("level_current") is False:
        raise ValueError("TwinBridge leveling is not current")
    # TwinBridge already subtracts the sensor lever arm in leveled_body.
    body = obj.get("leveled_body", obj)
    return {key: body[key] for key in ("x", "y", "z", "yaw", "stamp")}


def bounded(cmd):
    values = [cmd[k] for k in ("dx", "dy", "dtheta")]
    if any(type(v) not in (float, int) or not math.isfinite(v) for v in values):
        raise ValueError("invalid move_to")
    dx, dy, yaw = values
    scale = 2.5 / max(2.5, math.hypot(dx, dy))
    return dx * scale, dy * scale, max(-.75, min(.75, yaw))


def main(argv=None, connection=connect):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", default=DEFAULT_SERVER)
    images = parser.add_mutually_exclusive_group(required=True)
    images.add_argument("--image-path", type=Path)
    images.add_argument("--image-url")
    parser.add_argument("--odom-url")
    parser.add_argument("--steps", type=int, default=0, help="0 loops until stopped or arrived")
    parser.add_argument("--interval", type=float, default=.5)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", dest="live", action="store_false")
    mode.add_argument("--live", action="store_true")
    parser.set_defaults(live=False)
    parser.add_argument("--executor", help="site Python module exposing move_to and stop")
    args = parser.parse_args(argv)
    if args.steps < 0 or not math.isfinite(args.interval) or args.interval < 0:
        parser.error("invalid steps or interval")
    if args.live and not args.executor:
        parser.error("--live requires --executor MODULE with move_to(dx,dy,dtheta) and stop()")

    def api(path, data=None, headers=None):
        return request(args.server, path, data, headers, connection)

    adapter = None
    last_frame = None
    try:
        if args.live:
            if api("/health")["reloc"] not in ("gpt", "codex"):
                raise RuntimeError("refusing live execution with synthetic localization")
            module = importlib.import_module(args.executor)
            if not all(callable(getattr(module, k, None)) for k in ("move_to", "stop")):
                raise ValueError("executor must implement move_to and stop")
            adapter = module
        count = 0
        while not args.steps or count < args.steps:
            if args.image_path:
                stamp = args.image_path.stat().st_mtime_ns
                jpeg = args.image_path.read_bytes()
                source = args.image_path.name
            else:
                with urllib.request.urlopen(args.image_url, timeout=10) as response:
                    stamp = response.headers.get("X-Frame-Time")
                    jpeg = response.read()
                source = urlsplit(args.image_url).path.rsplit("/", 1)[-1]
            if args.live and (stamp is None or stamp == last_frame):
                raise RuntimeError("missing or repeated live frame timestamp")
            last_frame = stamp
            headers = {"Content-Type": "image/jpeg", "X-Frame-Source": source}
            if args.odom_url:
                headers["X-Odom"] = json.dumps(read_odom(args.odom_url), allow_nan=False)
            cmd = api("/api/step", jpeg, headers)
            count += 1
            if cmd["action"] in ("stop", "arrived"):
                print(cmd["action"], cmd["reason"], flush=True)
                break
            if cmd["action"] != "move_to":
                raise ValueError("unknown action")
            dx, dy, yaw = bounded(cmd)
            print(f"{'live' if adapter else 'dry-run'} {cmd['mode']} "
                  f"move_to({dx:.3f}, {dy:.3f}, {yaw:.3f})", flush=True)
            if adapter:
                health = api("/health")
                if health["stopped"] or health["reloc"] not in ("gpt", "codex"):
                    raise RuntimeError("policy stopped or changed")
                # The site operator owns clearance, watchdog, takeover and acknowledgement.
                if adapter.move_to(dx, dy, yaw) is not True:
                    raise RuntimeError("executor did not acknowledge completion")
            if not args.steps or count < args.steps:
                time.sleep(args.interval)
    except KeyboardInterrupt:
        print("Interrupted, requesting TAP stop", file=sys.stderr)
        try:
            if adapter:
                adapter.stop()
                adapter = None
        finally:
            api("/api/stop", b"")
    finally:
        if adapter:
            adapter.stop()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, RuntimeError, ImportError, http.client.HTTPException) as exc:
        sys.exit(str(exc))
