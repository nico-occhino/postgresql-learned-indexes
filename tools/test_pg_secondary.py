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

    def test_proxy(self):
        from pg_secondary import harness_proxy
        rows = [dict(series='dpg-rerun',workload='W1',arm=a,S=2,batch=b,query_start=0,
                     replay_only=False,maintenance_seconds=t)
                for a,t in [('dli_best',2),('hnsw',1)] for b in range(1,21)]
        targets = {a:{b:dict(target=dict(mean_ns=t,p50_ns=t)) for b in range(1,21)}
                   for a,t in [('dli_best',1000000),('hnsw',2000000)]}
        def proxy(records):
            return harness_proxy(records,targets,'dpg-rerun',2)
        self.assertAlmostEqual(proxy(rows)['break_even_qf'],1/45)
        self.assertEqual(proxy(rows+[dict(rows[0],query_start=125)]),proxy(rows))
        self.assertIsNone(proxy(rows[1:])['break_even_qf'])
        with self.assertRaises(ValueError):
            proxy(rows+[rows[1]])
        with self.assertRaises(ValueError):
            proxy([dict(rows[0],series='dpg')])
        targets['dli_best'][1]['target']=None
        self.assertIsNone(proxy(rows)['break_even_qf'])

    def test_cleanup(self):
        from pg_secondary import matched_cleanup
        r = dict(arm='hnsw',workload='W2',set='test_ind_1',batch=1,replay_only=False,
                 grid=[30],k_eff=30,plan_hash='p',query_hash='q',hardware='amd',query_start=0)
        v = dict(r,control_vacuum_s=60)
        result = matched_cleanup([r],[v,dict(v,replay_only=True)])
        self.assertEqual((len(result),result[0]['mean_s'],result[0]['n']),(10,60,1))
        for bad in ([r],[v,v],[dict(v,query_hash='other')]):
            with self.assertRaises(ValueError):
                matched_cleanup([r],bad)
