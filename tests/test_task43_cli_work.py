import unittest
from native.dli.experiments.task43_arms import arm_spec
from native.dli.experiments.task43_shard_query import INDEX_TRACE, SETTINGS, index_work, AccountedReply
from native.dli.experiments.task43_coordinator import coordinate
from native.dli.experiments.distributed_coordinator import ShardReply, shard_for


class CliWorkTests(unittest.TestCase):
    def test_model_kinds_share_native_score_contract(self):
        raw='CLI generation=71 logits=100 buckets=3 slots=50 tombstones=5 visibility_probes=45 scored=37'
        for arm,method in [('CLI','cli'),('C-CLI','ccli')]:
            self.assertEqual(arm_spec(arm).b_max,500)
            self.assertEqual(arm_spec(arm).method,method)
            self.assertEqual(SETTINGS[method],('cli.search_budget','cli.trace_search'))
            self.assertEqual(index_work(method,tuple(map(int,INDEX_TRACE[method].fullmatch(raw).groups()))),37)
        self.assertEqual(arm_spec('CLI').side_relations,('cli_research.generations',))

    def test_invalid_cli_trace_rejected(self):
        for trace in [(1,2), (0,100,1,10,0,10,10), (1,100,1,10,11,0,10), (1,100,1,10,1,10,9)]:
            with self.assertRaises(ValueError): index_work('cli',trace)

    def test_cli_fanout_sums_point_and_executor_work(self):
        for method in ('cli','ccli'):
            ids=[next(i for i in range(1,1000) if shard_for(i,2)==s) for s in range(2)]
            def fake(_db,shard,actual,_budget,_query,_predicate):
                self.assertEqual(actual,method)
                work=index_work(method,(71,100,3,50,5,45,37))
                return AccountedReply(ShardReply(shard,((ids[shard],0.1),),work+1,100),work,1,110)
            result=coordinate([object(),object()],method,1000,'[1,0]',request_fn=fake)
            self.assertEqual(result['scored_total'],76)
            self.assertEqual(result['index_scored'],[37,37])
