"""Pinned C-CLI algorithm known answers independent of the AM."""

import unittest
from unittest.mock import patch

import numpy as np

from native.cli.trainer import CentroidRouter, Settings, configure_runtime, maintain


class CentroidKnownAnswers(unittest.TestCase):
    def test_split_replaces_parent_and_appends_child(self):
        original = CentroidRouter(np.eye(2, dtype=np.float32)).encode()
        ids = np.arange(100, dtype=np.uint64)
        values = np.tile([1, 0], (len(ids), 1)).astype(np.float32)
        assignments = np.array([0] * 61 + [1] * 39)
        state = dict(bucket_ids=[0, 1], next_bucket=2, buckets_last=2, bucket_max=60,
                     generation=1, batch=1, imbalance=False, initial_entropy=0)
        centers = np.array([[0., -1.], [-1., 0.]], dtype=np.float32)
        with patch("native.cli.trainer.targets", return_value=(centers, np.zeros(61, dtype=int))) as fit:
            model, receipt = maintain(ids, values, assignments, ids[:2], original, state, Settings())
        fit.assert_called_once()
        self.assertEqual(receipt["path"], "split")
        self.assertEqual(receipt["bucket_ids"], [0, 1, 2])
        self.assertIsNone(receipt["replay_rows"])
        self.assertIsNone(receipt["entropy"])
        np.testing.assert_array_equal(CentroidRouter.decode(model).centers, [[0, -1], [0, 1], [-1, 0]])

    def test_growth_dedrift_replaces_ascending_ids(self):
        old = np.eye(21, dtype=np.float32)
        ids = np.arange(84, dtype=np.uint64)
        values = np.repeat(old, 4, axis=0)
        assigned = np.repeat(np.arange(0, 42, 2), 4)
        state = dict(bucket_ids=list(range(0, 42, 2)), next_bucket=41, buckets_last=2, bucket_max=20,
                     generation=4, batch=2, imbalance=False, initial_entropy=0)
        learned = -old[:4]
        with patch("native.cli.trainer.targets", return_value=(learned, np.zeros(8, dtype=int))):
            model, receipt = maintain(ids, values, assigned, ids[:0], CentroidRouter(old).encode(), state, Settings())
        self.assertTrue(receipt["growth"])
        self.assertTrue(receipt["recluster"])
        self.assertIsNone(receipt["fine_tune_epochs_run"])
        self.assertEqual(receipt["clusters"][0]["labels"], [0, 2, 4, 6])
        result = CentroidRouter.decode(model).centers
        np.testing.assert_array_equal(result[:4], learned)
        np.testing.assert_array_equal(result[4:], old[4:])

    def test_dot_tie_uses_lowest_output_ordinal_and_rejects_nonunit(self):
        centers = np.array([[1, 0], [0, 1]], dtype=np.float32)
        model = CentroidRouter.decode(CentroidRouter(centers).encode())
        query = np.array([[0.707, 0.707]], dtype=np.float32)
        self.assertEqual(int(model.logits(query).argmax()), 0)
        with self.assertRaisesRegex(ValueError, "unit"):
            CentroidRouter(centers * 2).encode()


if __name__ == "__main__":
    configure_runtime(1)
    unittest.main()
