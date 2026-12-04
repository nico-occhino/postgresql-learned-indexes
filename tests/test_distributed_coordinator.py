import unittest
from native.dli.experiments.distributed_coordinator import (
    ShardReply, fanout, membership_digest, merge_replies, shard_for,
)


class CoordinatorTests(unittest.TestCase):
    def ids(self, n):
        return [next(i for i in range(1, 1000) if shard_for(i, 2) == n),
                next(i for i in range(1000, 2000) if shard_for(i, 2) == n)]

    def test_hash_and_sorted_membership(self):
        self.assertEqual(membership_digest([3, 1, 2]), membership_digest([2, 3, 1]))
        self.assertNotEqual(membership_digest([1, 2]), membership_digest([1, 3]))
        with self.assertRaises(ValueError):
            membership_digest([1, 1])

    def test_merge_ties_and_request_work(self):
        a, b = self.ids(0), self.ids(1)
        replies = [ShardReply(1, ((b[0], 0.1), (b[1], 0.2)), 5, 7),
                   ShardReply(0, ((a[0], 0.1), (a[1], 0.4)), 3, 9)]
        result = merge_replies(replies, 2, 2)
        self.assertEqual(result["rows"], sorted([(a[0], 0.1), (b[0], 0.1)]))
        self.assertEqual(result["scored_total"], 8)
        self.assertEqual(result["shard_scored"], [3, 5])

    def test_reject_missing_duplicate_or_zero(self):
        a, b = self.ids(0), self.ids(1)
        ok = ShardReply(0, ((a[0], 0.1),), 1, 3)
        for replies in ([ok], [ok, ok], [ok, ShardReply(1, ((b[0], 0.2),), 0, 3)],
                        [ok, ShardReply(1, ((a[1], 0.2),), 1, 3)]):
            with self.assertRaises(ValueError):
                merge_replies(replies, 2)

    def test_fanout(self):
        a, b = self.ids(0), self.ids(1)
        result = fanout([lambda: ShardReply(0, ((a[0], 0.2),), 2, 5),
                         lambda: ShardReply(1, ((b[0], 0.1),), 3, 6)])
        self.assertEqual(result["rows"][0][0], b[0])
        self.assertEqual(result["scored_total"], 5)
        self.assertGreater(result["client_elapsed_ns"], 0)


if __name__ == "__main__":
    unittest.main()
