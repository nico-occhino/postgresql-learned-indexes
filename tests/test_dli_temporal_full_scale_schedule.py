"""Guard the 10M temporal schedule and its intentionally buffered corpus tail."""
import unittest

from native.dli.compaction_plan import plan_drain
from native.dli.experiments.run_native_resource_pilot import (
    BUFFER_ROWS,
    FULL_CORPUS_ROWS,
    supports_row_count,
)
from native.dli.experiments.validate_temporal_resource_pilot import supports_expected_rows
from native.dli.experiments.validate_temporal_scale_gate import parse_memory_bytes


class FullScaleTemporalScheduleTests(unittest.TestCase):
    def test_only_aligned_prefixes_and_pinned_full_corpus_are_supported(self):
        self.assertTrue(supports_row_count(5_000))
        self.assertTrue(supports_row_count(5_500_000))
        self.assertTrue(supports_row_count(FULL_CORPUS_ROWS))
        self.assertFalse(supports_row_count(5_001))
        self.assertFalse(supports_row_count(5_505_000))
        self.assertFalse(supports_row_count(FULL_CORPUS_ROWS - 1))
        self.assertFalse(supports_row_count(FULL_CORPUS_ROWS + 5_000))

    def test_independent_validator_accepts_the_full_corpus_tail(self):
        self.assertTrue(supports_expected_rows(FULL_CORPUS_ROWS))
        self.assertTrue(supports_expected_rows(5_500_000))
        self.assertFalse(supports_expected_rows(FULL_CORPUS_ROWS - 1))
        self.assertFalse(supports_expected_rows(FULL_CORPUS_ROWS + 5_000))

    def test_full_schedule_keeps_the_191_row_tail_out_of_publications(self):
        rows = FULL_CORPUS_ROWS
        publications = rows // BUFFER_ROWS
        levels = []
        target_levels = []
        training_events = 0
        reuse_events = 0

        # This is a cheap deterministic schedule replay, not a substitute for
        # the PostgreSQL run. It checks that the existing policy tops out at
        # the already measured level four and leaves exactly 191 rows buffered.
        for _ in range(publications):
            plan = plan_drain(BUFFER_ROWS, 10, BUFFER_ROWS, levels)
            target_levels.append(plan.target_level)
            training_events += plan.target_existing_points == 0
            reuse_events += plan.target_existing_points > 0
            levels.extend([0] * max(0, plan.target_level - len(levels)))
            levels[:plan.target_level] = [0] * (plan.target_level - 1) + [plan.output_points]

        self.assertEqual(publications, 2_024)
        self.assertEqual(max(target_levels), 4)
        self.assertEqual(levels, [0, 220_000, 4_400_000, 5_500_000])
        self.assertEqual(sum(levels), 10_120_000)
        self.assertEqual(rows - sum(levels), 191)
        self.assertEqual((training_events, reuse_events), (206, 1_818))

    def test_pbs_memory_units_are_parsed_without_decimal_gib_confusion(self):
        self.assertEqual(parse_memory_bytes("153gb"), 153 * 1024**3)
        self.assertEqual(parse_memory_bytes("1024kb"), 1024**2)
        self.assertEqual(parse_memory_bytes("4096b"), 4096)


if __name__ == "__main__":
    unittest.main()
