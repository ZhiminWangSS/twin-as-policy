"""Loopback TAP HTTP service and a read-only RFC 6455 pose stream."""
import argparse
import base64
import hashlib
import io
import json
import os
import socket
import struct
import threading
from dataclasses import asdict
from email.parser import BytesParser
from email.policy import default
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from PIL import Image

from .policy import Policy
from .protocol import GoalRequest, ObstaclePatch, OdomSample
from .relocalizer import CodexAstraRelocalizer, GptAstraRelocalizer, MockRelocalizer, RelocError

MAX_BODY = 12 * 1024 * 1024
GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def encode(obj):
    return json.dumps(obj, allow_nan=False, separators=(",", ":")).encode()


def parse_step(headers, body):
    mime = headers.get_content_type()
    source = headers.get("X-Frame-Source", "")
    odom = headers.get("X-Odom")
    if odom is not None:
        odom = json.loads(odom)
    if mime == "application/json":
        obj = json.loads(body)
        if not isinstance(obj, dict) or not isinstance(obj.get("image_b64"), str):
            raise ValueError("expected image_b64")
        jpeg = base64.b64decode(obj["image_b64"], validate=True)
        odom, source = obj.get("odom", odom), obj.get("frame_source", source)
    elif mime == "multipart/form-data":
        header = ("Content-Type: " + headers["Content-Type"] + "\r\n\r\n").encode()
        msg = BytesParser(policy=default).parsebytes(header + body)
        jpeg = None
        for part in msg.iter_parts():
            name = part.get_param("name", header="content-disposition")
            data = part.get_payload(decode=True)
            if name in ("image", "file", "jpeg") or part.get_content_type() == "image/jpeg":
                jpeg = data
            elif name == "odom":
                odom = json.loads(data)
            elif name == "frame_source":
                source = data.decode()
    elif mime in ("image/jpeg", "application/octet-stream") or not headers.get("Content-Type"):
        jpeg = body
    else:
        raise ValueError("expected application/json, image/jpeg or multipart/form-data")
    if not isinstance(source, str) or len(source) > 256:
        raise ValueError("invalid frame_source")
    if not jpeg or not jpeg.endswith(b"\xff\xd9"):
        raise ValueError("missing or truncated JPEG")
    try:
        try:
            image = Image.open(io.BytesIO(jpeg), formats=["JPEG"])
        except TypeError:  # Older Pillow
            image = Image.open(io.BytesIO(jpeg))
        with image:
            if image.format != "JPEG":
                raise ValueError("invalid JPEG")
            if image.width * image.height > 20000000:
                raise ValueError("JPEG too large")
            image.load()
    except (Image.DecompressionBombError, OSError, SyntaxError) as exc:
        raise ValueError("invalid JPEG") from exc
    return jpeg, None if odom is None else OdomSample.parse(odom), source


class Server(ThreadingHTTPServer):
    def __init__(self, address, policy, bind_and_activate=True, pages=False):
        self.console_origins = {"http://127.0.0.1:8000", "http://localhost:8000"}
        if pages:
            self.console_origins.add("https://zhiminwangss.github.io")
        self.policy = policy
        self.peers = set()
        self.peer_lock = threading.Lock()
        super().__init__(address, Handler, bind_and_activate)

    def broadcast(self, cmd):
        payload = encode({**asdict(cmd.twin_pose), **cmd.gcj02})
        with self.peer_lock:
            peers = list(self.peers)
        for peer in peers:
            try:
                peer.frame(1, payload)
            except OSError:
                try:
                    peer.connection.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    def server_close(self):
        with self.peer_lock:
            for peer in self.peers:
                try:
                    peer.connection.shutdown(2)
                except OSError:
                    pass
        try:
            self.policy.worker.shutdown(wait=False, cancel_futures=True)
        except TypeError:  # Python 3.8
            self.policy.worker.shutdown(wait=False)
        super().server_close()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 15

    def log_message(self, *args):
        pass

    def console_request(self):
        return (self.headers.get("Origin") in self.server.console_origins
                and urlsplit(self.path).path in ("/api/goal", "/api/latest.jpg"))

    def do_OPTIONS(self):
        if not self.console_request():
            return self.reply({"error": "untrusted origin"}, 403)
        self.reply({"ok": True})

    def reply(self, obj, status=200):
        jpeg = isinstance(obj, bytes)
        body = obj if jpeg else encode(obj)
        self.send_response(status)
        self.send_header("Content-Type", "image/jpeg" if jpeg else "application/json")
        if self.console_request():
            self.send_header("Access-Control-Allow-Origin", self.headers["Origin"])
            self.send_header("Vary", "Origin")
            if self.command == "OPTIONS":
                method = "POST" if urlsplit(self.path).path == "/api/goal" else "GET"
                self.send_header("Access-Control-Allow-Methods", method)
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
                self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        p = self.server.policy
        if path == "/health":
            with p.lock:
                self.reply(dict(ok=True, stopped=p.stopped, goal=p.goal,
                                reloc=("codex" if isinstance(p.reloc, CodexAstraRelocalizer)
                                       else "gpt" if isinstance(p.reloc, GptAstraRelocalizer)
                                       else "mock"),
                                patches=len(p.world.patches)))
        elif path == "/api/latest.jpg" and p.world.latest_jpeg:
            self.reply(p.world.latest_jpeg)
        elif path == "/go2_odom":
            self.websocket()
        else:
            self.reply({"error": "not found"}, 404)

    def do_POST(self):
        if self.headers.get("Origin") or self.headers.get("Sec-Fetch-Site") == "cross-site":
            if (not self.console_request() or urlsplit(self.path).path != "/api/goal"
                    or self.headers.get_content_type() != "application/json"):
                return self.reply({"error": "untrusted browser request"}, 403)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if self.headers.get("Transfer-Encoding") or not 0 <= size <= MAX_BODY:
                return self.reply({"error": "use Content-Length up to 12 MiB"}, 413)
            body = self.rfile.read(size)
            if len(body) != size:
                raise ValueError("truncated request")
            path = urlsplit(self.path).path
            p = self.server.policy
            if path == "/api/step":
                cmd = p.step(*parse_step(self.headers, body))
                if cmd.twin_pose:
                    self.server.broadcast(cmd)
                self.reply(cmd.to_dict())
                return
            with p.lock:
                if path == "/api/goal":
                    p.goal = GoalRequest.parse(json.loads(body)).resolve(p.world)
                elif path == "/api/patch_obstacle":
                    patch = ObstaclePatch.parse(json.loads(body))
                    p.world.patch_obstacle(**asdict(patch))
                elif path == "/api/clear_patches":
                    p.world.clear_patches()
                elif path in ("/api/stop", "/api/resume"):
                    p.pause(path == "/api/stop")
                else:
                    return self.reply({"error": "not found"}, 404)
                result = dict(ok=True, goal=p.goal, stopped=p.stopped, patches=len(p.world.patches))
            self.reply(result)
        except (ValueError, OverflowError, RecursionError) as exc:
            self.reply({"error": str(exc)}, 400)

    def frame(self, opcode, data):
        n = len(data)
        length = bytes([n]) if n < 126 else struct.pack("!BH", 126, n)
        with self.send_lock:
            # Drop slow subscribers rather than blocking a motion response.
            frame = bytes([128 | opcode]) + length + data
            if self.connection.send(frame, socket.MSG_DONTWAIT) != len(frame):
                raise ConnectionError("slow receiver")

    def websocket(self):
        origin = self.headers.get("Origin")
        if origin and urlsplit(origin).hostname not in ("127.0.0.1", "localhost", "::1",
                                                        "zhiminwangss.github.io"):
            return self.reply({"error": "untrusted origin"}, 403)
        key = self.headers.get("Sec-WebSocket-Key", "")
        try:
            valid_key = len(base64.b64decode(key, validate=True)) == 16
        except ValueError:
            valid_key = False
        if (not valid_key or self.headers.get("Upgrade", "").lower() != "websocket"
                or "upgrade" not in self.headers.get("Connection", "").lower()
                or self.headers.get("Sec-WebSocket-Version") != "13"):
            return self.reply({"error": "expected WebSocket upgrade"}, 400)
        accept = base64.b64encode(hashlib.sha1((key + GUID).encode()).digest()).decode()
        self.send_response(101)
        self.send_header("Upgrade", "websocket")
        self.send_header("Connection", "Upgrade")
        self.send_header("Sec-WebSocket-Accept", accept)
        self.send_lock = threading.Lock()
        self.close_connection = True
        with self.server.peer_lock:
            self.end_headers()
            self.server.peers.add(self)
        try:
            # Browser clients are passive. Only masked control frames are supported.
            self.connection.settimeout(None)
            while True:
                header = self.rfile.read(2)
                if len(header) != 2:
                    return
                code, size = header
                if code not in (0x88, 0x89, 0x8a) or not 128 <= size <= 253:
                    self.frame(8, struct.pack("!H", 1002))
                    return
                mask = self.rfile.read(4)
                data = self.rfile.read(size-128)
                if len(mask) != 4 or len(data) != size-128:
                    return
                data = bytes(v ^ mask[i % 4] for i, v in enumerate(data))
                if code == 0x88:
                    self.frame(8, data if len(data) != 1 else struct.pack("!H", 1002))
                    return
                if code == 0x89:
                    self.frame(10, data)
        except OSError:
            pass
        finally:
            with self.server.peer_lock:
                self.server.peers.discard(self)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8780)
    parser.add_argument("--reloc", choices=("mock", "gpt", "codex"), default="mock")
    parser.add_argument("--model", default="gpt-6.3-astra")
    parser.add_argument("--start", default="Go2", help="initial waypoint hint")
    parser.add_argument("--pages", action="store_true", help="allow project Pages origin to submit goals and read JPEGs")
    parser.add_argument("--allow-stairs", action="store_true")
    parser.add_argument("--reloc-interval-s", type=float, default=10.)
    parser.add_argument("--reloc-interval-m", type=float, default=5.)
    args = parser.parse_args()
    try:
        if args.reloc == "mock":
            reloc = MockRelocalizer()
        elif args.reloc == "codex":
            reloc = CodexAstraRelocalizer(args.model)
        else:
            reloc = GptAstraRelocalizer(args.model)
        policy = Policy(reloc, args.reloc_interval_s, args.reloc_interval_m,
                        args.allow_stairs, args.start)
    except (KeyError, ValueError, RelocError) as exc:
        parser.error(str(exc))
    with Server((args.host, args.port), policy, pages=args.pages) as service:
        console_port = int(os.environ.get("CONSOLE_PORT", "8000"))
        service.console_origins.add(f"http://127.0.0.1:{console_port}")
        print(f"TAP ({args.reloc}) http://{args.host}:{service.server_port}", flush=True)
        try:
            service.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
