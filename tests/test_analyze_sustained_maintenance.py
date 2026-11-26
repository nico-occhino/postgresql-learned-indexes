import unittest

from native.dli.experiments.analyze_sustained_maintenance import backlog_windows, writer_p99_sensitivity


class MaintenanceAnalysisTests(unittest.TestCase):
    def test_unavailable_samples_are_not_empty_buffers(self):
        samples = [
            {"sample": 90, "state": None},
            {"sample": 100, "state": {"ready": False, "buffer_entries": 2}},
            {"sample": 115, "state": {"ready": True, "buffer_entries": 5000}},
            {"sample": 130, "state": None},
        ]
        windows = backlog_windows(samples, start=100)
        self.assertEqual([row["peak_buffer_entries"] for row in windows], [None, 5000, None])
        self.assertEqual([row["unavailable"] for row in windows], [1, 0, 1])
        self.assertEqual(windows[1]["ready_observed"], 1)

    def test_writer_pair_keeps_schedule_blocks_aligned(self):
        locked = [{"batch": i, "start": 10 * i, "end": 10 * i + 1} for i in range(6)]
        unlocked = [{"batch": i, "start": 10 * i, "end": 10 * i + .5} for i in range(6)]
        report = writer_p99_sensitivity(locked, unlocked, block=3, replicates=25)
        self.assertEqual(report["difference_ms"], -500)
        self.assertEqual(report["exploratory_interval_ms"], [-500, -500])
        with self.assertRaisesRegex(ValueError, "blocks do not match"):
            writer_p99_sensitivity(locked, list(reversed(unlocked)), block=3)
