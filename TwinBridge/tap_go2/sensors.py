"""Onboard, read-only camera/odometry workers. No command publisher or image files."""
import base64
import hashlib
import json
import math
import os
import pkgutil
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path

CAL = Path('/home/unitree/geonav_go2/fast_lio_calib.json')


def wrap(a):
    return math.atan2(math.sin(a), math.cos(a))


def number(x):
    return type(x) in (float, int) and math.isfinite(x)


def pair(rows, stamp, max_skew=.09):
    """Interpolate leveled lidar poses, then remove the lever arm exactly once."""
    if not number(stamp) or not rows:
        raise ValueError("missing odometry")
    for i, r in enumerate(rows):
        if (len(r) < 7 or r[0] != 'O' or not all(number(v) for v in r[1:7])
                or r[1] <= 0 or not -100 < r[6] < 650 or math.hypot(*r[2:5]) > 1000
                or i and r[1] <= rows[i-1][1]):
            raise ValueError("invalid odometry")
    before = next((r for r in reversed(rows) if r[1] <= stamp), None)
    after = next((r for r in rows if r[1] >= stamp), None)
    close = min(rows, key=lambda r: abs(r[1]-stamp))
    skew = close[1]-stamp
    if abs(skew) > max_skew:
        raise ValueError("camera/odometry skew")
    t, x, y, z, yaw = close[1:6]
    kind = 'exact' if not skew else 'nearest'
    if before and after and before != after:
        dt = after[1]-before[1]
        if dt > .22:
            raise ValueError("odometry gap")
        k = (stamp-before[1])/dt
        x, y, z = (before[j]+k*(after[j]-before[j]) for j in (2, 3, 4))
        yaw = wrap(before[5]+k*wrap(after[5]-before[5]))
        kind, t = 'interpolated', stamp
    return dict(x=x-.295*math.cos(yaw), y=y-.295*math.sin(yaw), z=z,
                yaw=wrap(yaw), stamp=t), kind, round(1000*skew, 2)


def worker(filename):
    # Package the original site readers verbatim, including their DDS/SDK settings.
    source = ((Path(__file__).resolve().parents[1]/filename).read_bytes() if Path(__file__).is_file()
              else pkgutil.get_data('tap_go2', filename))
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
    env['LD_LIBRARY_PATH'] = '/home/unitree/cyclonedds_ws/install/cyclonedds/lib:' + env.get('LD_LIBRARY_PATH', '')
    return subprocess.Popen([sys.executable, '-Bu', '-c', source.decode()], env=env,
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=-1)


class Onboard:
    def __init__(self):
        self.cv = threading.Condition()
        self.done = threading.Event()
        self.error = self.epoch = self.picture = None
        self.poses = deque(maxlen=120)
        self.health_at = self.consumed = self.last_stamp = 0.
        self.current = False
        self.remote = 'UNKNOWN'
        self.children = []
        self.threads = []

    def spawn(self, fn, *args):
        def guarded():
            try:
                fn(*args)
                if not self.done.is_set():
                    raise RuntimeError("sensor closed")
            except Exception as exc:
                with self.cv:
                    self.error = self.error or exc
                    self.cv.notify_all()
        t = threading.Thread(target=guarded, daemon=True)
        self.threads.append(t)
        t.start()

    def __enter__(self):
        self.identity = CAL.read_bytes()
        self.timebase = time.time()-time.monotonic()
        try:
            for name in ('reader.py', 'camera.py'):
                self.children.append(worker(name))
            self.spawn(self.read_odom, self.children[0])
            self.spawn(self.poll, self.children[0])
            self.spawn(self.capture, self.children[1])
            return self
        except BaseException:
            self.close()
            raise

    def poll(self, proc):
        while not self.done.wait(.25):
            if CAL.read_bytes() != self.identity or abs(time.time()-time.monotonic()-self.timebase) > .25:
                raise RuntimeError("calibration or clock changed")
            proc.stdin.write(b'poll\n')
            proc.stdin.flush()

    def ingest(self, row):
        with self.cv:
            if row[0] == 'H':
                if not row[5] or (self.epoch and row[5] != self.epoch):
                    self.poses.clear()
                    self.picture = None
                    raise RuntimeError("FAST-LIO epoch changed, reset TAP before reconnecting")
                self.epoch, self.current, self.remote = row[5], row[3] is True, row[4]
                self.health_at = time.monotonic()
            elif row[0] == 'O' and self.epoch:
                if self.poses:
                    prev = self.poses[-1]
                    dt = row[1]-prev[1]
                    if dt == 0:
                        return
                    if not 0 < dt <= 1.2 or math.dist(row[2:5],prev[2:5]) > max(.45,5*dt) or abs(wrap(row[5]-prev[5])) > max(.7,6*dt):
                        raise RuntimeError("odometry discontinuity")
                self.poses.append(row)
            self.cv.notify_all()

    def read_odom(self, proc):
        for line in proc.stdout:
            if line.startswith((b'["H"', b'["O"')):
                self.ingest(json.loads(line))

    def capture(self, proc):
        last = None
        while not self.done.is_set():
            proc.stdin.write(b'next\n')
            proc.stdin.flush()
            for line in proc.stdout:
                if line.startswith(b'{'):
                    frame = json.loads(line)
                    break
            else:
                return
            if 'jpeg' in frame:
                jpg = base64.b64decode(frame.pop('jpeg'), validate=True)
                digest = hashlib.sha256(jpg).digest()
                if (digest != last and 4 <= len(jpg) <= 450000 and jpg[:2] == b'\xff\xd8'
                        and jpg[-2:] == b'\xff\xd9' and 0 <= frame['fetch_ms'] <= 500):
                    last = digest
                    with self.cv:
                        self.picture = (frame, jpg)
                        self.cv.notify_all()
            self.done.wait(.35)

    def healthy(self):
        with self.cv:
            if self.error:
                raise RuntimeError(str(self.error))
            return (self.current and bool(self.poses) and time.monotonic()-self.health_at < .85
                    and -.1 < time.time()-self.poses[-1][1] < .35)

    def sample(self, timeout=12):
        deadline = time.monotonic()+timeout
        with self.cv:
            while time.monotonic() < deadline:
                if self.error:
                    raise RuntimeError(str(self.error))
                if self.picture and self.poses and time.monotonic()-self.health_at < .85:
                    info, jpg = self.picture
                    t = info['stamp']
                    if (t > self.consumed and 0 <= time.time()-t < .65 and
                            (self.poses[-1][1] >= t or time.time()-t > .28)):
                        self.consumed = t
                        try:
                            body, kind, skew = pair(list(self.poses), t)
                        except ValueError:
                            continue
                        if body['stamp'] <= self.last_stamp:
                            continue
                        self.last_stamp = body['stamp']
                        return dict(seq=info['seq'], frame_stamp=t, fetch_ms=info['fetch_ms'],
                                    epoch=self.epoch, level_current=self.current, remote=self.remote,
                                    pair=kind, skew_ms=skew, odom=body, jpeg=jpg)
                self.cv.wait(.06)
        raise TimeoutError("no fresh matched front/odometry sample")

    def close(self):
        self.done.set()
        for proc in self.children:
            if proc.poll() is None:
                proc.terminate()
        for proc in self.children:
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        for t in self.threads:
            t.join(timeout=.5)
        for proc in self.children:
            proc.stdin.close()
            proc.stdout.close()

    def __exit__(self, *_):
        self.close()
