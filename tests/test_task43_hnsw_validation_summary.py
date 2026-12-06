import unittest
from native.dli.experiments.summarize_hnsw_validation_diagnostic import summarize_rows,panels


def fixture():
    for w in ('W1','W2'):
        for b in range(21):
            for p in panels(w):
                for q in range(64):
                    for m in ('strict_order','relaxed_order'):
                        yield dict(workload=w,batch=b,panel=p,query=q,mode=m,cap=1000,
                                   raw_count=1000,index_scored=1001,rerank_scored=100,total_scored=1101,
                                   missing_gold_ids=[],pass_=True,stop_reason='cap',tuple_limit=False,
                                   memory_limit=False,exhausted=False,exact_reranked_top30=True,
                                   strict_equals_projected_relaxed=True)


def rows():
    for r in fixture():
        r['pass']=r.pop('pass_');yield r


class ValidationSummaryTests(unittest.TestCase):
    def test_complete_known_answer(self):
        groups=summarize_rows(rows())
        self.assertEqual(len(groups),26)
        self.assertTrue(all(g['queries']==1344 for g in groups))
        self.assertTrue(all(g['coverage_failed_queries']==0 for g in groups))

    def test_missing_observation_rejected(self):
        data=list(rows());data.pop()
        with self.assertRaisesRegex(ValueError,'incomplete'):summarize_rows(data)

    def test_failed_coverage_remains_descriptive_failure(self):
        data=list(rows());data[0].update(raw_count=999,missing_gold_ids=[42],exhausted=True,
                                        stop_reason='exhaustion',exact_reranked_top30=False)
        data[0]['pass']=False
        groups=summarize_rows(data)
        failed=[g for g in groups if g['coverage_failed_queries']]
        self.assertEqual(len(failed),1)
        self.assertEqual(failed[0]['missing_exact_ID_examples'],[42])
        self.assertEqual(failed[0]['stop_reasons']['exhaustion'],1)
