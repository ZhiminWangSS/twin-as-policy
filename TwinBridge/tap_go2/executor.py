"""TAP executor. One blocking supervised proposal through the private Pilot socket.

A client cannot send Start or renew MPC leases. Only the existing operator UI can.
"""
import json
import math
import os
import secrets
import socket
import threading
import time

SOCKET_ENV = 'TWINBRIDGE_TAP_SOCKET'
MAX_STEP_M = 2.5  # TAP next_action / go2_thin_client wire limit
EPS = 1e-9  # ENU round-trip error at the inclusive boundaries


def validate(x, y, yaw):
    if not all(type(v) in (int, float) and math.isfinite(v) for v in (x, y, yaw)):
        raise ValueError('invalid goal')
    d, bearing = math.hypot(x, y), math.atan2(y, x)
    if not .10-EPS <= d <= MAX_STEP_M+EPS or abs(bearing) > math.radians(20+EPS):
        raise ValueError('replan required: outside Pilot envelope')
    if abs(yaw-bearing) > 1e-5:
        raise ValueError('independent final yaw unsupported')


class Executor:
    # Allow the 20 s preview, up to 31 s of movement, and the release receipt.
    def __init__(self, path=None, timeout=55):
        self.path, self.timeout = path, timeout
        self.lock = threading.Lock()
        self.active = None
        self.result = None

    def stop(self):
        # The operator cancels on client disconnect as well as on an explicit stop.
        with self.lock:
            if self.active:
                self.active[1].set()
            return self.result

    def move_to(self, dx, dy, dtheta, *, check=None, epoch=None, stamp=None):
        validate(dx, dy, dtheta)
        path = self.path or os.environ.get(SOCKET_ENV)
        if not path or not os.path.isabs(path):
            raise RuntimeError('private Pilot socket not configured')
        token = secrets.token_hex(16)
        cancel = threading.Event()
        with self.lock:
            if self.active:
                raise RuntimeError('another proposal is active')
            self.active = (token, cancel)
            self.result = None
        result = {'id': token, 'state':'unconfirmed', 'released':False}
        deadline = time.monotonic()+self.timeout
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
                sock.settimeout(.5)
                sock.connect(path)

                def send(op, **fields):
                    msg = dict(op=op, id=token, **fields)
                    sock.sendall((json.dumps(msg, allow_nan=False)+'\n').encode())

                if cancel.is_set():
                    return False
                send('propose', dx=dx, dy=dy, dtheta=dtheta, epoch=epoch, stamp=stamp)
                sock.settimeout(.08)
                buf = b''
                next_check = 0.
                stopping = False
                while time.monotonic() < deadline:
                    now = time.monotonic()
                    if not stopping and now >= next_check:
                        try:
                            if check and not check():
                                cancel.set()
                        except Exception:
                            # Lost policy health or sensor worker. Cancel and still await release.
                            cancel.set()
                        if not cancel.is_set():
                            send('status')
                        next_check = now+.15
                    if cancel.is_set() and not stopping:
                        stopping = True
                        send('cancel')
                        deadline = min(deadline, time.monotonic()+2.)
                    try:
                        data = sock.recv(2048)
                    except socket.timeout:
                        continue
                    if not data or len(buf)+len(data)>4096:
                        return False
                    buf += data
                    if b'\n' not in buf:
                        continue
                    answer = json.loads(buf.split(b'\n',1)[0])
                    if not isinstance(answer, dict) or answer.get('id') != token:
                        return False
                    result = answer
                    return (not cancel.is_set() and answer.get('state') == 'done'
                            and answer.get('released') is True)
                return False
        finally:
            with self.lock:
                self.result = result
                self.active = None


_instance = Executor()


def move_to(dx, dy, dtheta):
    return _instance.move_to(dx, dy, dtheta)


def stop():
    return _instance.stop()
