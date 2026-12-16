"""Hardware-free regression for the Astra startup RLock and expired replies."""
import sys
import math
from types import SimpleNamespace
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pilot import agent
from tap_go2 import executor


class TestPilotMotion(unittest.TestCase):
    def test_agent_and_executor_agree_on_tap_range(self):
        limits = agent.motion_limits(SimpleNamespace)
        self.assertEqual(agent.MAX_STEP_M, executor.MAX_STEP_M)
        self.assertEqual(limits.max_v, .10)
        self.assertEqual(limits.max_w, .25)
        self.assertEqual(limits.client_lease_s, .70)
        self.assertEqual(limits.stall_timeout_s, 2.)
        self.assertEqual(agent.motion_timeout(.15), 8)
        for d in (.10, .21, .60, 1., 2.5):
            for angle in (-20.000000000000675, 0., 20.):
                a = math.radians(angle)
                x, y = d*math.cos(a), d*math.sin(a)
                executor.validate(x, y, a)
                self.assertLessEqual(math.hypot(x,y), limits.max_distance_m)
                self.assertLessEqual(abs(agent.bounded(x, y)), limits.max_yaw_deg)
            t = agent.motion_timeout(d)
            self.assertGreater(t, d / limits.max_v)
            self.assertLessEqual(t, limits.max_duration_s)
            self.assertGreater(executor.Executor().timeout, 20+t)
        for x, y in [(.09,0), (2.50001,0), (0,.60), (-.6,0), (.60,.22), (math.nan,0)]:
            self.assertRaises(ValueError, agent.bounded, x, y)


class Engine:
    def __init__(self):
        self.lock = threading.RLock()
        self.calls = []

    def status(self, action_id):
        with self.lock:
            self.calls.append(action_id)


class TestPilotLease(unittest.TestCase):
    def setUp(self):
        self.engine = Engine()
        self.lease = agent.ClientLease()
        self.lease.start('A', 10.)
        self.now = 10.
        timer = patch.object(agent, 'clock', lambda: self.now)
        timer.start()
        self.addCleanup(timer.stop)

    def test_init_holds_lock_for_1450ms(self):
        def client():
            for tick in range(1, 15):
                self.now = 10. + tick * .1
                self.lease.accept('A', self.now - .02)
                self.lease.forward(self.engine)

        with self.engine.lock:
            reader = threading.Thread(target=client, daemon=True)
            reader.start()
            reader.join(timeout=1.)
            self.assertFalse(reader.is_alive(), 'SSH reader blocked on engine')
            self.assertEqual(self.lease.received, 14)
            self.assertEqual(self.engine.calls, [])
            self.now = 11.45
            self.lease.forward(self.engine)
            self.lease.forward(self.engine)
        self.assertEqual(self.engine.calls, ['A'])
        self.assertAlmostEqual(self.lease.deadline, 11.38 + .65)

    def test_no_client_lease_no_update(self):
        self.now = 10.5
        self.lease.accept('B', 10.49)
        self.lease.accept('A', 10.04)
        self.lease.accept('A', 10.51)
        self.lease.forward(self.engine)
        self.assertEqual(self.engine.calls, [])
        self.assertEqual(self.lease.deadline, 10.65)

    def test_expired_pending_cannot_be_replayed(self):
        self.now = 10.2
        self.lease.accept('A', 10.19)
        self.now = 10.61
        self.lease.forward(self.engine)
        self.now = 10.86
        self.lease.accept('A', 10.85)
        self.lease.forward(self.engine)
        self.assertEqual(self.engine.calls, [])
        self.assertLess(self.lease.deadline, self.now)

    def test_stop_irrevocable_during_init(self):
        self.now = 10.1
        self.lease.accept('A', 10.09)
        self.lease.cancel()
        self.lease.accept('A', 10.1)
        self.lease.forward(self.engine)
        self.assertEqual(self.engine.calls, [])
        self.assertEqual(self.lease.deadline, 0.)
        with self.assertRaises(RuntimeError):
            self.lease.start('B', 10.1)

    def test_out_of_order_and_duplicate(self):
        self.now = 10.15
        for stamp in (10.12, 10.11, 10.12):
            self.lease.accept('A', stamp)
            self.lease.forward(self.engine)
        self.assertEqual(self.engine.calls, ['A'])


if __name__ == '__main__':
    unittest.main()
