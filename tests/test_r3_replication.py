import unittest

import numpy as np

from native.dli.experiments.analyze_r3_replication import bucket_size, paired_tost


class R3ReplicationTests(unittest.TestCase):
    def test_equivalence_uses_paired_dispersion_and_requires_every_batch(self):
        qdrant = np.full((20, 1000), 0.8)
        postgres = qdrant.copy() + 0.01
        self.assertTrue(paired_tost(postgres, qdrant)["all_batches_equivalent"])
        # The mean falls within the margin. Paired variation puts the upper
        # confidence limit outside it.
        postgres[7, :500] = 0.925
        postgres[7, 500:] = 0.713
        result = paired_tost(postgres, qdrant)
        self.assertTrue(result["per_batch"][6]["equivalent"])
        self.assertLess(result["per_batch"][7]["delta_pp"], 2)
        self.assertGreater(result["per_batch"][7]["ci90_pp"][1], 2)
        self.assertFalse(result["all_batches_equivalent"])
        with self.assertRaisesRegex(ValueError, "all 20 batches"):
            paired_tost(postgres[:1], qdrant[:1])

    def test_imbalance_includes_empty_allocated_buckets(self):
        self.assertEqual(bucket_size([0, 0, 3, 9]),
                         {"maximum":9, "mean":3, "nonempty":2, "max_over_mean":3})
        self.assertEqual(bucket_size([0])["max_over_mean"], None)
