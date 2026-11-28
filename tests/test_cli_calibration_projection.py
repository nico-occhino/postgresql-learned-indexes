import json
from pathlib import Path
import tempfile
import unittest

from native.cli.experiments.project_calibration import estimates, summarize
from native.cli.experiments.replication_contract import EXHAUSTIVE, GRID


class CalibrationProjectionTest(unittest.TestCase):
    def write(self, path, *, complete):
        names = ("mq_val", "ids_val", "ood_val")
        with path.open("w") as stream:
            def emit(row):
                stream.write(json.dumps(row) + "\n")
            emit(dict(kind="identity", scope="calibration_only", seed=20261202, arm="CLI",
                      b_max=500, panels=names))
            for b in range(3):
                emit(dict(kind="batch", batch=b, live=100, publication="build" if not b else "published",
                          ingest_s=1, maintenance_inclusive_s=2, trainer_wall_s=1, trainer_peak_rss_kib=3))
                for p in names:
                    for q in range(64):
                        for budget in (*GRID, EXHAUSTIVE, "exact"):
                            emit(dict(kind="query", batch=b, panel=p, position=q, budget=budget, scored=100, wall_s=1))
            if complete:
                emit(dict(kind="complete", checked_queries=576, query_configurations=10944))

    def test_incomplete_receipt_cannot_yield_rates(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "calibration.jsonl"
            self.write(path, complete=False)
            with self.assertRaisesRegex(ValueError, "incomplete"):
                summarize(path)

    def test_margin_and_arm_transfer_are_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "calibration.jsonl"
            self.write(path, complete=True)
            measured = summarize(path)
        self.assertTrue(all(row["scores_per_s"] == 100 for row in measured["rates"].values()))
        plan = dict(scenario="shift", seed=20261201, batches=[
            dict(live_count=100, sets={name: {"n": 1000} for name in ("mq", "ids", "ood")})
            for _ in range(20)])
        rows = estimates(measured, {"W3": plan})
        self.assertEqual([row["arm"] for row in rows], ["CLI", "CLI-I", "C-CLI"])
        self.assertEqual([row["request_hours_ceiled"] for row in rows], [476, 476, 476])
        self.assertEqual([row["calibrated_arm"] for row in rows], [True, False, False])
