"""Known-answer and decision-rule tests for the temporal DLI quality analysis."""
import json
from pathlib import Path
import unittest

import numpy as np

from native.dli.experiments.analyze_temporal_quality import (
    bootstrap, decide_penalty, decide_replication, pg_curve, recall_differences, qdrant_curve, read_jsonl, summary, work_at)

FIXTURES = Path(__file__).with_name("fixtures")


class QdrantKnownAnswerTests(unittest.TestCase):
    """The port must reproduce the Qdrant Emma-path in-job numbers from its own rows."""

    @classmethod
    def setUpClass(cls):
        cls.rows = read_jsonl(FIXTURES / "qdrant_emma_10m_e1_rows.jsonl")
        cls.meta = json.loads((FIXTURES / "qdrant_emma_10m_e1_rows.meta.json").read_text())

    def test_work_at_target_matches_in_job_analysis(self):
        for eval_set in ("val", "test"):
            for policy in ("mdn_code", "static_flat"):
                got = summary(qdrant_curve(self.rows, eval_set, policy))["work_at_target"]
                want = self.meta["in_job_work_at_target"][eval_set][policy]
                self.assertAlmostEqual(got, want, places=6, msg=f"{eval_set}/{policy}")

    def test_identical_engines_replicate(self):
        curve = qdrant_curve(self.rows, "test", "mdn_code")
        ratio = bootstrap(curve, curve, lambda x, y: x / y, resamples=200)
        self.assertEqual(ratio["point"], 1.0)
        self.assertEqual(decide_replication(ratio), "replicated")

    def test_static_flat_is_not_equivalent_to_e1(self):
        e1 = qdrant_curve(self.rows, "test", "mdn_code")
        static = qdrant_curve(self.rows, "test", "static_flat")
        ratio = bootstrap(e1, static, lambda x, y: x / y, resamples=200)
        self.assertGreater(ratio["ci95"][0], 1.25)
        self.assertEqual(decide_replication(ratio), "not_replicated")
        # Qdrant's own penalty passes the preregistered R1a threshold.
        self.assertEqual(decide_penalty(ratio), "supported")

    def test_recall_difference_of_identical_curves_is_zero(self):
        curve = qdrant_curve(self.rows, "test", "mdn_code")
        for row in recall_differences(curve, curve, resamples=100):
            self.assertEqual(row["difference"], 0.0)
            self.assertEqual(row["ci95"], [0.0, 0.0])


class CurveTests(unittest.TestCase):
    def test_interpolation_never_extrapolates(self):
        self.assertEqual(work_at([0.95, 0.97], [1, 2], [0, 0], 0.90)[2], "below_range")
        self.assertEqual(work_at([0.5, 0.6], [1, 2], [0, 0], 0.90)[2], "not_reached")
        w, share, status = work_at([0.8, 1.0], [100.0, 300.0], [10.0, 10.0], 0.90)
        self.assertEqual((w, status), (200.0, "ok"))
        self.assertAlmostEqual(share, 0.05)

    def test_pg_curve_scores_recall_against_reference(self):
        gold = {0: list(range(1, 31)), 1: list(range(31, 61))}
        rows = [{"set": "test", "query": q, "budget": b, "ids": gold[q][:k] + list(range(1000, 1030 - k)),
                 "scored_total": b, "plain_scored_upper_bound": 0}
                for q in (0, 1) for b, k in ((10, 15), (20, 30))]
        budgets, R, W, _, queries = pg_curve(rows, "test", gold)
        self.assertEqual((budgets, queries), ([10, 20], [0, 1]))
        np.testing.assert_allclose(R, [[0.5, 1.0], [0.5, 1.0]])
        np.testing.assert_allclose(W, [[10, 20], [10, 20]])

    def test_inconclusive_when_interval_straddles_a_bound(self):
        ratio = {"point": 1.2, "ci95": [1.1, 1.4], "valid_resamples": 10000, "resamples": 10000}
        self.assertEqual(decide_replication(ratio), "inconclusive")


if __name__ == "__main__":
    unittest.main()
