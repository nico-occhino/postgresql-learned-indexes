"""The 15 Dec exception only applies to a proven zero-candidate IVFFlat reply."""
import os
import unittest
from contextlib import nullcontext
from types import SimpleNamespace as NS
from native.dli.experiments.task43_coordinator import coordinate
from native.dli.experiments.task43_g1 import recall_g1
from native.dli.experiments.task43_shard_query import prepare


class Connection:
    autocommit=True
    info=NS(transaction_status=NS(name='IDLE'))

    def __init__(self, ids=None, distances=None, trace=(0,), executor=0, ns=100):
        self.result=(ids,distances,ns)
        self.trace=trace
        self.executor=executor

    def add_notice_handler(self,fn):
        self.handler=fn

    def remove_notice_handler(self,fn):
        assert self.handler==fn
        del self.handler

    def transaction(self):
        return nullcontext()

    def execute(self,sql,*params):
        if 'task43_search(' in sql:
            for n in self.trace:
                self.handler(NS(message_primary=f'IVFFlat candidate distance calls={n}'))
            return NS(fetchone=lambda:self.result)
        return NS(fetchone=lambda:(self.executor,))


class EmptyIVF(unittest.TestCase):
    def assert_empty(self,db):
        with self.assertRaises(ValueError):
            coordinate([db],'ivfflat',1,'[1,0,0]')
        raw=[]
        merged=coordinate([db],'ivfflat',1,'[1,0,0]',empty_audit=raw)
        self.assertEqual(raw[0]['traces'],['IVFFlat candidate distance calls=0'])
        self.assertEqual(merged['scored_total'],0)
        self.assertEqual(merged['rows'],[])
        self.assertEqual(recall_g1([],range(1,31),30),
                         dict(hits=0,k_eff=30,recall=0.0,excluded=False))
        return raw[0]

    def test_exact_zero(self):
        self.assertIsNone(self.assert_empty(Connection())['raw_ids'])
        self.assertEqual(self.assert_empty(Connection([],[]))['raw_distances'],[])

    def test_reject(self):
        for db in (Connection(trace=()),Connection(trace=(0,0)),Connection(trace=(1,)),
                   Connection(executor=1),Connection(ns=0),Connection([1],[]),
                   Connection(None,[]),Connection([],None),Connection([1],[0.2],executor=1)):
            with self.assertRaises(ValueError):
                coordinate([db],'ivfflat',1,'[1,0,0]',empty_audit=[])
        for arm in ('cli','dli','hnsw'):
            with self.assertRaises(ValueError):
                coordinate([Connection()],arm,1,'[1,0,0]',empty_audit=[])

    @unittest.skipUnless(os.getenv('EMPTY_IVF_DSN'),'requires disposable PostgreSQL')
    def test_vacuumed_cluster(self):
        import psycopg
        with psycopg.connect(os.environ['EMPTY_IVF_DSN'],autocommit=True,prepare_threshold=None) as db:
            db.execute("CREATE EXTENSION IF NOT EXISTS vector")
            db.execute("CREATE TEMP TABLE live(id int PRIMARY KEY,embedding halfvec(3) NOT NULL)")
            db.execute("""INSERT INTO live SELECT i, CASE WHEN i<=500 THEN '[1,0,0]'
                          ELSE '[0,1,0]' END::halfvec FROM generate_series(1,1000)i""")
            db.execute("CREATE INDEX t_idx ON live USING ivfflat(embedding halfvec_cosine_ops) WITH (lists=2)")
            db.execute("DELETE FROM live WHERE id<=500")
            db.execute("VACUUM (INDEX_CLEANUP ON,ANALYZE) live")
            prepare(db)
            raw=self.assert_empty(db)
            self.assertIsNone(raw['raw_ids'])
            self.assertIsNone(raw['raw_distances'])
            audit=[]
            result=coordinate([db],'ivfflat',2,'[1,0,0]',empty_audit=audit)
            self.assertEqual(len(result['rows']),30)
            self.assertGreater(result['scored_total'],0)
            self.assertEqual(audit,[])
