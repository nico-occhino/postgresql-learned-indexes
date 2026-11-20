import json
from pathlib import Path
import unittest

from native.dli.compaction_plan import MAX_BIGINT, CompactionPlan, plan_drain


class CompactionPlanTests(unittest.TestCase):
    def test_threshold_and_partial_refill(self):
        self.assertIsNone(plan_drain(50, 2, 49, [50]))
        self.assertEqual(
            plan_drain(50, 2, 50, [50]),
            CompactionPlan(1, (), 50, 50, 100, 100),
        )

    def test_qdrant_first_run_rewrite_sequence(self):
        levels = []
        publications = []
        for _ in range(6):
            plan = plan_drain(50_000, 2, 50_000, levels)
            self.assertIsNotNone(plan)
            level = plan.target_level
            publications.append((level, plan.output_points))
            levels.extend([0] * max(0, level - len(levels)))
            levels[:level] = [0] * (level - 1) + [plan.output_points]
        repo_root = Path(__file__).resolve().parents[1]
        reference = repo_root / "docs/research/qdrant_dynamic_300k_reference.json"
        observed = json.loads(reference.read_text(encoding="utf-8"))["geometric"]
        self.assertEqual(
            [list(publication) for publication in publications],
            observed["original_publications_target_level_output_points"],
        )
        self.assertEqual(
            sum(n for _, n in publications), observed["original_cumulative_output_points"]
        )
        self.assertEqual(levels, [0, 0, 300_000])

    def test_carry_and_empty_level(self):
        self.assertEqual(plan_drain(2, 2, 2, [3, 0, 3]),
                         CompactionPlan(2, (1,), 2, 0, 5, 8))
        self.assertEqual(plan_drain(2, 2, 10, [0, 0]),
                         CompactionPlan(3, (1, 2), 10, 0, 10, 16))

    def test_invalid_snapshot_and_overflow(self):
        for arguments in [(0, 2, 0, []), (2, 1, 0, []), (2, 2, -1, []),
                          (2, 2, 1, [5]), (2, 2, 1, [True])]:
            with self.subTest(arguments=arguments):
                with self.assertRaises(ValueError):
                    plan_drain(*arguments)
        with self.assertRaisesRegex(OverflowError, "level capacity"):
            plan_drain(1 << 62, 2, 1 << 62, [])
        with self.assertRaisesRegex(OverflowError, "occupancy"):
            plan_drain(1, 2, MAX_BIGINT, [2])
