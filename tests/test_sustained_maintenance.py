import time
import unittest
from threading import Event, Thread

from native.dli.experiments.sustained_maintenance import PublicationLog


class PublicationLogTests(unittest.TestCase):
    def test_does_not_acknowledge_sql_generation_before_relay_records_it(self):
        log = PublicationLog()
        started = Event()
        done = Event()
        errors = []

        def waiter():
            started.set()
            try:
                log.await_generation(28, time.monotonic() + 5)
                done.set()
            except RuntimeError as error:
                errors.append(error)

        thread = Thread(target=waiter)
        thread.start()
        try:
            self.assertTrue(started.wait(1))
            log.record(27)
            self.assertFalse(done.wait(.03))
            log.record(28)
            self.assertTrue(done.wait(1))
        finally:
            log.close()
            thread.join(timeout=5)
        self.assertFalse(errors)

    def test_closed_stream_cannot_confirm_missing_committed_generation(self):
        log = PublicationLog()
        log.record(27)
        log.close()
        with self.assertRaisesRegex(RuntimeError, "committed generation 28"):
            log.await_generation(28, time.monotonic() + 1)
