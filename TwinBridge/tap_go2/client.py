"""Run on the Go2. The default --check inspects locally, without a server."""
import argparse
import http.client
import json
import math
import signal
import sys
import threading
import time
from urllib.parse import urlsplit
from .sensors import Onboard, number


class Policy:
    def __init__(self, url):
        p = urlsplit(url)
        if (not p.hostname or p.path.strip('/') or p.username or p.password or p.query or p.fragment
                or p.scheme not in ('http', 'https')):
            raise ValueError('expected a policy origin')
        if p.scheme == 'http' and p.hostname not in ('localhost', '127.0.0.1', '::1'):
            raise ValueError('use HTTPS or a trusted local tunnel')
        self.host, self.port = p.hostname, p.port
        self.conn = http.client.HTTPSConnection if p.scheme == 'https' else http.client.HTTPConnection

    def request(self, path, data=None, headers=None, timeout=3):
        c = self.conn(self.host, self.port, timeout=timeout)
        try:
            c.request('GET' if data is None else 'POST', path, data, headers or {})
            res = c.getresponse()
            raw = res.read(1048577)
            if res.status != 200 or len(raw)>1048576:
                raise RuntimeError('TAP %s HTTP %s' % (path, res.status))
            obj = json.loads(raw)
            if not isinstance(obj, dict):
                raise ValueError('invalid TAP response')
            return obj
        finally:
            c.close()

    def health(self, timeout=3):
        return self.request('/health', timeout=timeout)

    def step(self, sample):
        if sample['level_current'] is not True:
            raise RuntimeError('previous leveling: upload blocked')
        headers = {'Content-Type':'image/jpeg', 'X-Frame-Source':'go2-front',
                   'X-Frame-Time':str(sample['frame_stamp']), 'X-Frame-Id':str(sample['seq']),
                   'X-Odom-Epoch':sample['epoch'],
                   'X-Odom':json.dumps(sample['odom'], allow_nan=False)}
        return self.request('/api/step', sample['jpeg'], headers, timeout=40)


def ready(info, proposal=False):
    return (info.get('ok') is True and info.get('stopped') is False and info.get('goal') is not None
            and info.get('reloc') in (('gpt',) if proposal else ('mock', 'gpt')))


def check_command(cmd):
    action = cmd.get('action')
    if action in ('arrived','stop'):
        return None
    if action != 'move_to' or cmd.get('mode') != 'dual_rate':
        raise ValueError('unexpected policy action or mode')
    xyz = tuple(cmd.get(k) for k in ('dx','dy','dtheta'))
    if not all(number(v) for v in xyz) or math.hypot(*xyz[:2])>2.500001 or abs(xyz[2])>.75:
        raise ValueError('bad TAP command')
    return xyz


def report(**fields):
    print(json.dumps(fields, ensure_ascii=False, allow_nan=False), flush=True)


def cycle(source, policy, propose, halt):
    sample = source.sample()
    summary = dict(seq=sample['seq'], stamp=sample['frame_stamp'], skew_ms=sample['skew_ms'],
                   pairing=sample['pair'], jpg_bytes=len(sample['jpeg']), fetch_ms=sample['fetch_ms'],
                   level_current=sample['level_current'], remote=sample['remote'])
    if not policy:
        report(mode='check', **summary)
        return True
    if not sample['level_current'] or not source.healthy():
        raise RuntimeError('stale leveling or odometry: no image sent')
    intent = policy.health()
    if not ready(intent, propose):
        raise RuntimeError('policy not ready: verify mode, pause state and goal')
    if halt.is_set() or not source.healthy() or not -.1 <= time.time()-sample['frame_stamp'] < .85:
        raise RuntimeError('expired observation')
    start = time.monotonic()
    cmd = policy.step(sample)
    elapsed = time.monotonic()-start
    vector = check_command(cmd)
    report(mode='proposal' if propose else 'dry-run', server=intent['reloc'], action=cmd['action'],
           reason=cmd.get('reason'), move=vector, latency_ms=round(elapsed*1000),
           corrected=cmd.get('relocalized'), confidence=cmd.get('reloc_confidence'), **summary)
    if not vector or halt.is_set():
        return False
    if not propose:
        return True

    # Delayed bootstrap may update the server anchor; never run its old action.
    from .executor import Executor
    if sample['pair']=='nearest' or time.time()-sample['frame_stamp']>.85:
        raise RuntimeError('stale or one-sided observation, request a fresh step')

    def still_valid():
        if halt.is_set() or not source.healthy() or source.remote != 'AUTO':
            return False
        q = policy.health(timeout=.3)
        return (ready(q, True) and q['goal']==intent['goal']
                and q.get('goal_revision')==intent.get('goal_revision'))

    if not still_valid():
        raise RuntimeError('goal or local readiness changed')
    agent = Executor()
    try:
        ok = agent.move_to(*vector, check=still_valid, epoch=sample['epoch'], stamp=sample['odom']['stamp'])
    finally:
        report(receipt=agent.result)
    if not ok:
        raise RuntimeError('proposal not completed; inspect local operator receipt')
    # One user-approved motion per invocation. No unattended chain or automatic retry.
    return False


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--check', action='store_true')
    modes.add_argument('--dry-run', action='store_true')
    modes.add_argument('--propose', action='store_true', help='one candidate, requires separate operator confirmation')
    parser.add_argument('--server', help='trusted local tunnel or HTTPS origin')
    parser.add_argument('--steps', type=int, default=1, help='0 loops until stopped')
    parser.add_argument('--interval', type=float, default=.5)
    parser.add_argument('--duration', type=float, default=0)
    args = parser.parse_args(argv)
    if (not number(args.interval) or args.interval<0 or args.steps<0 or
            not number(args.duration) or args.duration<0 or args.propose and args.steps!=1):
        parser.error('invalid timing or step count')
    if bool(args.server) != bool(args.dry_run or args.propose):
        parser.error('--server is required only with --dry-run or --propose')
    halt = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: halt.set())
    try:
        policy = Policy(args.server) if args.server else None
        with Onboard() as source:
            n, started = 0, time.monotonic()
            while not halt.is_set() and (not args.steps or n<args.steps):
                if args.duration and time.monotonic()-started>=args.duration:
                    break
                n += 1
                if not cycle(source, policy, args.propose, halt):
                    break
                if not args.steps or n<args.steps:
                    halt.wait(args.interval)
        report(finished=True, samples=n, elapsed_s=round(time.monotonic()-started, 2), interrupted=halt.is_set())
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, http.client.HTTPException) as exc:
        print('Go2: '+str(exc), file=sys.stderr)
        return 1
    return 0
