import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from native.dli.experiments.analyze_r3_descriptive import (
    checked_files, contrast, summarize, verify_shared_plan,
)
from native.dli.experiments.analyze_shift_imbalance import occupied_imbalance


class DescriptiveAnalysisTest(unittest.TestCase):
    def test_fixed_paired_difference(self):
        left = [np.full(4, .75), np.full(4, .875)]
        right = [np.full(4, .5), np.full(4, .75)]
        self.assertEqual(contrast(left, right), {"mean": .1875, "ci95": [.1875, .1875]})

    def test_curves_use_actual_scoring_and_hide_cross_engine_latency(self):
        values = np.array([[(.50, 2., 100.), (1., 4., 200.)]])
        self.assertEqual(summarize(values, (80,), latency=False),
                         [{"budget": 80, "recall_at_30": .75, "mean_scored": 150.}])
        self.assertEqual(summarize(values, (80,), latency=True)[0]["latency_ms_p50_p95_p99"],
                         [3., 3.9, 3.98])

    def test_manifest_rejects_modified_input_and_duplicate_entries(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "input").write_bytes(b"original")
            manifest = root / "SHA256SUMS"
            line = hashlib.sha256(b"original").hexdigest() + "  ./input\n"
            manifest.write_text(line)
            checked_files(root, "SHA256SUMS", ["input"])
            manifest.write_text(line * 2)
            with self.assertRaisesRegex(ValueError, "duplicate"):
                checked_files(root, "SHA256SUMS", ["input"])
            manifest.write_text(line)
            (root / "input").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "unverified"):
                checked_files(root, "SHA256SUMS", ["input"])

    def test_shared_plan_checks_each_batch_queries_and_the_common_queries(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            expected = {
                "scenario": "shift", "rows": 10, "seed": 1, "meta": {}, "gold_rule": "",
                "batches": [], "files": {},
            }
            for batch in range(2):
                ids = f"batch_{batch:02d}/ids.queries.f32"
                expected["batches"].append({"sets": {"ids": {"queries": ids},
                                                      "ood": {"queries": "ood.queries.f32"}}})
                for name in (ids, "ood.queries.f32"):
                    path = root / "plan" / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(name.encode())
                    expected["files"][name] = hashlib.sha256(path.read_bytes()).hexdigest()
            (root / "plan/plan.json").write_text(json.dumps(expected))
            manifest = root / "ARTIFACTS.SHA256"
            manifest.write_text("".join(f"{digest}  ./plan/{name}\n"
                                        for name, digest in expected["files"].items()))
            verify_shared_plan(root, expected, "ids")
            verify_shared_plan(root, expected, "ood")
            (root / "plan/batch_01/ids.queries.f32").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "unverified"):
                verify_shared_plan(root, expected, "ids")

    def test_trigger_groups_occupied_observations_by_ingestion_batch(self):
        batches = [{"index": 0, "inserts": 12499, "deletes": 0},
                   {"index": 1, "inserts": 2501, "deletes": 0}]
        decisions = [{"iteration": 1, "occupied": False},
                     {"iteration": 2, "occupied": True, "target_level": 1, "max_over_mean": 2.},
                     {"iteration": 3, "occupied": True, "target_level": 2, "max_over_mean": 3.}]
        self.assertEqual(occupied_imbalance(batches, iter(decisions)),
                         [{"batch": 0, "level": 1, "observations": 1, "maximum": 2., "mean": 2.},
                          {"batch": 1, "level": 2, "observations": 1, "maximum": 3., "mean": 3.}])
