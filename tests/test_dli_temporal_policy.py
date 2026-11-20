import unittest

from native.dli.temporal_policy import RouterAction, plan_temporal_merge, sample_size


class TemporalPolicyTests(unittest.TestCase):
    def test_empty_destination_trains_and_keeps_deeper_levels(self):
        plan = plan_temporal_merge(5000, 10, 5000, [0, 150_000])
        self.assertEqual(plan.geometry.target_level, 1)
        self.assertEqual(plan.geometry.source_levels, ())
        self.assertEqual(plan.buckets, 10)
        self.assertEqual(plan.router_action, RouterAction.TRAIN_EMPTY)
        self.assertEqual(plan.planned_training_samples, 5000)

    def test_ablation_keeps_geometry_and_changes_only_router_work(self):
        args = (5000, 10, 5000, [50_000, 55_000, 600_000])
        reuse = plan_temporal_merge(*args)
        retrain = plan_temporal_merge(*args, retrain_occupied=True)
        self.assertEqual(reuse.geometry, retrain.geometry)
        self.assertEqual(reuse.geometry.target_level, 2)
        self.assertEqual(reuse.geometry.source_levels, (1,))
        self.assertEqual(reuse.buckets, 100)
        self.assertEqual(reuse.geometry.output_points, 110_000)
        self.assertEqual(reuse.router_action, RouterAction.REUSE)
        self.assertEqual(reuse.vectors_to_assign, 55_000)
        self.assertEqual(reuse.planned_training_samples, 0)
        self.assertEqual(retrain.router_action, RouterAction.RETRAIN_OCCUPIED)
        self.assertEqual(retrain.vectors_to_assign, 110_000)
        self.assertEqual(retrain.planned_training_samples, 100_000)

    def test_large_level_can_exceed_sample_threshold(self):
        self.assertEqual(sample_size(5_005_000, 10_000), 400_000)
        self.assertEqual(sample_size(250_000, 10_000), 250_000)
        self.assertIsNone(plan_temporal_merge(5000, 10, 4999, [0, 55_000]))

    def test_real_10m_stream_reaches_ten_thousand_buckets(self):
        counts = []
        calls = []
        for _ in range(10_120_191 // 5000):
            merge = plan_temporal_merge(5000, 10, 5000, counts)
            level = merge.geometry.target_level
            counts.extend([0] * max(0, level - len(counts)))
            counts[:level] = [0] * (level-1) + [merge.geometry.output_points]
            calls.append(merge)
        self.assertEqual(len(calls), 2024)
        self.assertEqual(sum(counts), 10_120_000)
        self.assertEqual(max(p.buckets for p in calls), 10_000)
        self.assertEqual(max(p.planned_training_samples for p in calls), 400_000)
