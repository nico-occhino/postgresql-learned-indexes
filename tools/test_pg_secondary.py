import unittest
from pg_secondary import amortize, crossover, maintenance, service, snapshot


class Secondary(unittest.TestCase):
    def test_grid(self):
        rows = [dict(budget=i, query=0, k_eff=30, recall30_g1=h, scored_total=w, elapsed_ns=1000)
                for i,(w,h) in enumerate([(40000,24),(60000,27)])]
        result = snapshot(rows,'fpg',1)
        self.assertAlmostEqual(result['at_50k'],.85)
        self.assertEqual(service([result])['qps'],1e6)
        self.assertIsNone(result['target']['raw_candidates'])
        self.assertEqual(snapshot(rows[:1],'fpg',1)['method'],'capped')
        self.assertEqual(snapshot(rows[1:],'fpg',1)['method'],'unreachable')
        self.assertIsNone(service([snapshot(rows[:1],'fpg',1)]))
        with self.assertRaises(ValueError):
            snapshot(rows*2,'fpg',1)
        with self.assertRaises(ValueError):
            snapshot(rows,'fpg',2)
        self.assertEqual(snapshot([dict(rows[0],k_eff=0)],'fpg',1),{'excluded':'k=0'})

    def test_cost(self):
        a = dict(replay_only=False,batch=1,query_start=0,seconds=2,boundary='writes_plus_maintenance')
        self.assertEqual(maintenance([a,dict(a,replay_only=True),dict(a,query_start=1)], [1]),2)
        self.assertIsNone(maintenance([a],[1,2]))
        with self.assertRaises(ValueError):
            maintenance([a,a],[1])
        with self.assertRaises(ValueError):
            maintenance([dict(a,boundary='includes census')],[1])
        self.assertEqual(crossover((1,20),(2,10),10),1)
        self.assertEqual(amortize(1,20,10)[3], (1,3))
        self.assertEqual(crossover((1,20),(1,20),10),'equal')
