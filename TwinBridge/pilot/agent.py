"""Ephemeral Go2 process. No SDK motion object exists until a validated, unique start.
The astra-go2 SDK adapter retains the hardware remote and the native OA check.
"""
import fcntl, json, math, os, re, signal, sys, threading, time, secrets, queue
from collections import deque
from pathlib import Path

clock = time.monotonic
CHALLENGE_S = .40
APPROVAL_S = .65
# This file runs alone over SSH. Match the TAP protocol, not a local step cap.
MAX_STEP_M = 2.5
EPS = 1e-9
MAX_V = .10

def motion_timeout(distance):
    # Reserve the same 6 s for acquisition, alignment and settling as a 20 cm step.
    return max(8., 6. + min(distance, MAX_STEP_M) / MAX_V)

def motion_limits(Limits):
    return Limits(max_distance_m=MAX_STEP_M+EPS, max_yaw_deg=20,
                  max_duration_s=motion_timeout(MAX_STEP_M), max_v=MAX_V, max_w=.25,
                  position_tolerance_m=.04, yaw_tolerance_deg=5, stall_timeout_s=2., client_lease_s=.70)

class ClientLease:
    """One action, one producer. Only a fresh, consumed client reply can renew."""
    def __init__(self):
        self.job = None
        self.deadline = 0.
        self.pending = deque(maxlen=1)
        self.received = 0
        self.applied = 0

    def start(self, job, stamp):
        if self.job is not None:
            raise RuntimeError('action already issued')
        self.job = job
        self.deadline = stamp + APPROVAL_S

    def cancel(self):
        self.deadline = 0.
        self.pending.clear()

    def accept(self, job, stamp):
        # Called only by the SSH loop, after consuming a single-use challenge.
        now = clock()
        if (not self.job or job != self.job or now > self.deadline or
                not 0 <= now-stamp <= CHALLENGE_S or stamp+APPROVAL_S <= self.deadline):
            return
        self.deadline = stamp + APPROVAL_S
        self.received += 1
        self.pending.append(stamp)

    def forward(self, engine):
        # Engine._run holds its RLock throughout enable_auto. Never block the
        # SSH loop. The lock owner can drain the newest reply before _run checks
        # the lease. A tick, an old challenge or an empty slot cannot renew it.
        if not self.pending or not engine.lock.acquire(False):
            return
        try:
            try:
                stamp = self.pending.pop()
            except IndexError:
                return
            now = clock()
            if now <= self.deadline and 0 <= now-stamp <= CHALLENGE_S:
                engine.status(self.job)
                self.applied += 1
        finally:
            engine.lock.release()

def bounded(x, y):
    if any(type(v) not in (int,float) or not math.isfinite(v) for v in (x,y)):
        raise ValueError('invalid goal')
    d = math.hypot(x,y)
    bearing = math.degrees(math.atan2(y,x))
    if not .10-EPS <= d <= MAX_STEP_M+EPS or abs(bearing)>20+EPS:
        raise ValueError('outside pilot envelope')
    return max(-20., min(20., bearing))

def stable(h):
    vel = h.get('measured_velocity') or {}
    if h['remote_state']!='AUTO' or not h['standing'] or h['odom_error'] or h['source']!='disabled':
        return False
    if any(h[k] is None or not 0<=h[k]<maximum for k,maximum in [('odom_age_s',.25),('image_age_s',.8)]):
        return False
    return all(abs(vel.get(k,float('inf')))<.08 for k in ('vx_m_s','vy_m_s','wz_rad_s'))

def busy():
    for proc in Path('/proc').glob('[0-9]*'):
        if proc.name==str(os.getpid()):continue
        try:
            words=(proc/'cmdline').read_bytes().split(b'\0')
            if not words or b'python' not in words[0]:continue
            if any(w.endswith((b'/lightnav_bridge.py',b'/robot_service.py',b'/sdk_bridge.py')) or
                   w in (b'lightnav_bridge.py',b'sdk_bridge.py',b'robot_service.py',b'astra_go2.sdk_bridge') for w in words[1:]):
                return True
        except OSError:continue
    return False

def main(inspect):
    from astra_go2.core import Engine, Limits
    from astra_go2.mpc_worker import Solver
    from astra_go2.sdk_io import SdkIO
    # Preserve stdin for a single SSH owner. Reader never queues a second action.
    messages=queue.Queue(24)
    ended=threading.Event()
    out=sys.stdout
    sys.stdout=sys.stderr
    def send(**event):
        out.write('TB '+json.dumps(event,separators=(',',':'),allow_nan=False)+'\n')
        out.flush()
    def read():
        try:
            for line in sys.stdin:
                if len(line)>1024:break
                req=json.loads(line)
                if not isinstance(req,dict) or req.get('op')=='close':break
                messages.put_nowait(req)
        finally:ended.set()
    for sig in (signal.SIGTERM,signal.SIGHUP,signal.SIGINT):
        signal.signal(sig,lambda *_:ended.set())
    threading.Thread(target=read,daemon=True).start()
    locks=[]
    for file in ('/home/unitree/astra-go2.lock','/home/unitree/geonav_go2/.task.lock'):
        fd=open(file,'r')
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);locks.append(fd)
    if busy():raise RuntimeError('another controller active')
    limits=motion_limits(Limits)
    lease=ClientLease()
    class Guard(SdkIO):
        wanted=None
        def guard(self):
            if inspect or ended.is_set() or clock()>lease.deadline or not self.gate.valid(self.wanted):
                raise RuntimeError('approval expired or remote changed')
        def enable_auto(self):
            self.guard()
            before=clock()
            super().enable_auto()
            self.guard()
            lease.forward(engine)
            self.guard()
            print('[pilot] init_ms=%d client_replies=%d engine_updates=%d' %
                  (round((clock()-before)*1000),lease.received,lease.applied),flush=True)
        def command(self,v,w):
            if v or w:
                self.guard()
                if not (0<=v<=.10001 and abs(w)<=.25001):raise ValueError('velocity')
            super().command(v,w)
    solver=Solver(limits)
    io=None;engine=None
    try:
        io=Guard({'interface':'eth0'},allow_motion=False)
        engine=Engine(io,solver,limits)
        # Use onboard monotonic challenges to reject delayed start/lease packets.
        challenges={};seen=set();job=None;last_emit=0;last_ping=clock();start_at=None
        while not ended.is_set():
            now=clock()
            if now-last_ping>4:break
            if now-last_emit>=.09:
                last_emit=now
                challenge=secrets.token_hex(8)
                challenges={k:s for k,s in challenges.items() if now-s<CHALLENGE_S}
                challenges[challenge]=now
                h=io.health()
                start_at=(start_at or now) if stable(h) else None
                status={}
                if job and engine.lock.acquire(False):
                    try:status=engine.status()
                    finally:engine.lock.release()
                if job and status.get('state') in ('succeeded','failed','cancelled'):
                    io.allow_motion=False
                    print('[pilot] phase=%s result=%s client_replies=%d engine_updates=%d reason=%.100s' %
                          (status.get('phase'),status['state'],lease.received,lease.applied,status.get('reason')),flush=True)
                    send(op='result',id=job,state=status['state'],reason=status.get('reason'),
                         remaining=status.get('remaining_m'),released=status['stop_acknowledged'] and not status.get('stop_errors'))
                    # One accepted command per process, including failed actions.
                    break
                send(op='tick',key=challenge,inspect=inspect,ts=time.time(),remote=h['remote_state'],
                     generation=h['generation'],standing=h['standing'],odom=h['odom_age_s'],image=h['image_age_s'],
                     ready=bool(not job and start_at and now-start_at>=.8),run=job,
                     phase=status.get('phase'),remaining=status.get('remaining_m'))
            if job:
                if clock()>lease.deadline:
                    lease.cancel()
                    engine.stop()
                else:
                    lease.forward(engine)
            try:q=messages.get(timeout=.016)
            except queue.Empty:continue
            op=q.get('op')
            if op=='stop':
                if job:
                    lease.cancel();engine.stop()
                else:break
                continue
            stamp=challenges.pop(q.get('key'),None)
            if stamp is None or clock()-stamp>CHALLENGE_S:
                if op=='start':send(op='reject',reason='stale challenge')
                continue
            last_ping=clock()
            if op=='ping':continue
            if op=='lease' and job:
                lease.accept(q.get('id'),stamp)
            elif op=='start' and not job:
                try:
                    aid=q['id']
                    if inspect or not re.fullmatch('[a-f0-9]{32}',aid) or aid in seen:raise ValueError('start denied')
                    seen.add(aid)
                    angle=bounded(q['x'],q['y'])
                    h=io.health()
                    if not stable(h) or not start_at or clock()-start_at<.8 or q.get('generation')!=h['generation'] or busy():
                        raise RuntimeError('not ready')
                    io.wanted=h['generation'];lease.start(aid,stamp)
                    io.guard()
                    io.set_motion_enabled(True)
                    io.guard()
                    timeout=motion_timeout(math.hypot(q['x'],q['y']))
                    engine.move_to(q['x'],q['y'],angle,timeout_s=timeout,action_id=aid)
                    job=aid
                except Exception as exc:
                    io.allow_motion=False
                    send(op='reject',reason=str(exc)[:130]);break
    finally:
        try:
            if engine is not None:engine.close()
        finally:
            try:
                if io is not None:io.close()
            finally:solver.close()

if __name__=='__main__':
    main(sys.argv[1:]!=['supervised'])
