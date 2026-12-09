from types import SimpleNamespace
import unittest

from native.dli.experiments.maintain_temporal import wait_for_write


class Listener:
    def __init__(self, payloads):
        self.payloads = payloads
        self.seen = []
        self.closed = False
        self.timeout = None

    def notifies(self, *, timeout):
        self.timeout = timeout
        try:
            for value in self.payloads:
                self.seen.append(value)
                yield SimpleNamespace(payload=value)
        finally:
            self.closed = True


class MaintenanceNotifications(unittest.TestCase):
    def test_waits_for_own_heap_and_closes_listener(self):
        listener = Listener(["10", "20", "30"])
        wait_for_write(listener, "20", 1.0)
        self.assertEqual(listener.seen, ["10", "20"])
        self.assertEqual(listener.timeout, 1.0)
        self.assertTrue(listener.closed)

    def test_timeout_returns_to_polling(self):
        listener = Listener([])
        wait_for_write(listener, "20", 1.0)
        self.assertEqual(listener.seen, [])
        self.assertTrue(listener.closed)
