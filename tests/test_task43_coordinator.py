import unittest
from native.dli.experiments.distributed_coordinator import ShardReply, shard_for
from native.dli.experiments.task43_shard_query import AccountedReply
from native.dli.experiments.task43_coordinator import coordinate


class AccountedCoordinatorTests(unittest.TestCase):
    def test_components_and_merge(self):
        points = [next(i for i in range(1, 1000) if shard_for(i, 2) == shard)
                  for shard in range(2)]
        def fake(_connection, shard, _method, _budget, _query, _predicate):
            return AccountedReply(ShardReply(shard, ((points[shard], 0.1),), 4, 2), 3, 1, 5)
        result = coordinate([object(), object()], "hnsw", 50, "[1,0]", request_fn=fake)
        self.assertEqual(result["scored_total"], 8)
        self.assertEqual(result["index_scored"], [3, 3])
        self.assertEqual(result["executor_scored"], [1, 1])
        self.assertEqual(result["rows"], sorted([(points[0], 0.1), (points[1], 0.1)]))

    def test_explicit_rerank_is_forwarded_and_counted(self):
        def fake(_connection, shard, _method, _budget, _query, predicate, rerank):
            self.assertEqual(predicate, ("r", 100))
            self.assertEqual(rerank, 1000)
            return AccountedReply(ShardReply(shard, ((1, 0.1),), 1030, 2), 30, 1000, 5)
        result = coordinate([object()], "hnsw", 50, "[1,0]", ("r", 100),
                            rerank_limit=1000, request_fn=fake)
        self.assertEqual(result["scored_total"], 1030)
        self.assertEqual(result["executor_scored"], [1000])

    def test_reject_shared_connection_and_bad_work(self):
        connection = object()
        with self.assertRaises(ValueError):
            coordinate([connection, connection], "hnsw", 50, "[1,0]")
        def bad(_connection, shard, _method, _budget, _query, _predicate):
            return AccountedReply(ShardReply(shard, (), 4, 1), 1, 1, 1)
        with self.assertRaises(ValueError):
            coordinate([object()], "hnsw", 50, "[1,0]", request_fn=bad)


if __name__ == "__main__":
    unittest.main()
