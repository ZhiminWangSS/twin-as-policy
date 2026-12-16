"""Hardware-free regression for the Astra startup RLock and expired replies."""
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pilot import agent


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
