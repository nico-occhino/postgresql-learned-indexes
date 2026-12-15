import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import pg_delete_analysis as a


def reply(q, k, empty=False):
    return dict(arm='ivfflat', S=1, set='test', batch=4, query=q, budget=k, k_eff=30,
                ids=[] if empty else list(range(1,31)), recall30_g1=0 if empty else 30,
                scored_total=0 if empty else 60000, index_scored=[0 if empty else 59970],
                executor_scored=[0 if empty else 30], shard_scored=[0 if empty else 60000],
                shard_server_ns=[777 if empty else 10+q])


class DeleteAnalysis(unittest.TestCase):
    def test_denominators(self):
        # Nine perfect queries and one audited empty reach exactly 0.90.
        grid = {k:{q:a.normalize(reply(q,k,k==1 and q==0), 'ivfflat', {(4,1,0):777})
                   for q in range(10)} for k in a.GRID}
        o, secondary = a.reduce_batch(grid)
        self.assertEqual(o['ids'],list(range(10)))
        self.assertEqual(o['W'],54000)
        self.assertEqual(o['work'][0,0],0)
        self.assertEqual(o['hits'][0,0],0)
        self.assertEqual(o['lat'][0,0],777)
        self.assertEqual(o['L'],16)
        self.assertEqual(secondary['target']['recall'],0.9)
        self.assertEqual(secondary['target']['mean_ns'],(777+sum(range(11,20)))/10)
        for metric in ('work','latency'):
            result = a.estimator.compare({4:o},{4:o},metric,100,30,None)
            self.assertEqual(result['ci95'],[1,1])

    def test_interpolation_from_zero(self):
        grid = {k:{q:a.normalize(reply(q,k,k==1),'ivfflat',{(4,1,q):777})
                   for q in range(2)} for k in a.GRID}
        o, secondary = a.reduce_batch(grid)
        self.assertEqual(o['W'],54000)
        self.assertEqual(o['idx'],1)
        self.assertEqual(secondary['method'],'interpolated')
        self.assertAlmostEqual(secondary['at_50k'],5/6)

    def test_receipts_and_exclusions(self):
        self.assertEqual(len(a.REPLACES),10)
        for key,original in a.REPLACES.items():
            job=a.ATTEMPT2[original]
            self.assertTrue(a.replacement(key,job))
            for invalid in [original,'99999999']:
                with self.assertRaises(ValueError):
                    a.replacement(key,invalid)
            with self.assertRaises(ValueError):
                a.replacement('other',job)
        self.assertFalse(a.replacement('other','26516310'))
        # No attempt to read an original, and no inference when its replacement is missing.
        with self.assertRaisesRegex(ValueError,'incomplete window coverage'):
            a.analyze_arm(dict(complete=True,runs=[dict(job=j) for j in a.ATTEMPT2]),'.','W4','ivfflat')

    def test_invalid_empty(self):
        r=reply(0,1,True)
        proof={(4,1,0):777}
        for change in (dict(ids=[1]),dict(k_eff=0),dict(recall30_g1=1),dict(shard_scored=[1]),
                       dict(shard_server_ns=[778]),dict(scored_total=1,index_scored=[1])):
            with self.assertRaises(ValueError):
                a.normalize(dict(r,**change),'ivfflat',proof)
        for arm in a.GRIDS:
            with self.assertRaises(ValueError):
                a.normalize(dict(r,arm=arm),arm,{})
        with self.assertRaises(ValueError):
            a.normalize(reply(0,10000,True),'ivfflat',{(4,10000,0):777})

    def test_checksummed_audit_join(self):
        # Small synthetic window exercises the real checksums and driver gate reader.
        w=next(w for w in a.recovery() if w['id'] in a.REPLACES and w['batches']=='4:6' and w['workload']=='W4')
        w=dict(w,batches='4:5',queries='0:2')
        job=a.ATTEMPT2[a.REPLACES[w['id']]]
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)/f"pg-primary-{w['id']}-{job}.pbs-m1.metacentrum.cz"
            arm=d/'ivfflat'
            arm.mkdir(parents=True)
            run=dict(w,job=job,dir=str(d),grid=a.GRID,build=26336463)
            def seal():
                m=d/'SHA256SUMS'
                m.write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  ./'+str(p.relative_to(d))+'\n'
                                     for p in sorted(d.rglob('*')) if p.is_file() and p!=m))
                run['sha256sums_sha256']=a.digest(m)
            def write(name,items):
                (arm/name).write_text(''.join(json.dumps(x)+'\n' for x in items))
            (d/'server.log').write_text('database system is shut down')
            (d/'config-ivfflat.json').write_text(json.dumps(dict(arm='ivfflat',set='test',grid=a.GRID,
                query_start=0,query_end=2,eval_batches=[4],empty_ivf_20261215=True)))
            write('driver_complete.json',[dict(complete=True)])
            write('gates.json',[{'pass':True,'arm':'ivfflat','S':1,'counts':dict(membership=5,
                  global_oracle_independent=2,accounting=30,named_plans=15,exhaustive_global=2,exhaustive_shard=2)}])
            for f in ('runtime','oracle','plans'):
                write(f+'.jsonl',[{}])
            write('batches.jsonl',[dict(batch=b,shards=[dict(control_vacuum_s=1)]) for b in range(5)])
            write('rows.jsonl',[reply(q,k,q==0 and k==1) for q in range(2) for k in a.GRID])
            counts=[dict(batch=4,budget=k,measured=int(k==1),warmup=0) for k in a.GRID]
            write('empty_counts.json',[counts])
            proof=dict(arm='ivfflat',S=1,set='test',batch=4,query=0,budget=1,phase='measured',
                       raw_ids=None,raw_distances=None,traces=['IVFFlat candidate distance calls=0'],
                       executor_scored=0,server_ns=777)
            write('empty_replies.jsonl',[proof])
            seal()
            rows=list(a.window_rows(run,w,tmp))
            self.assertEqual(len(rows),30)
            self.assertEqual(rows[0]['elapsed_ns'],777)
            for change in (dict(phase='warmup'),dict(traces=[]),dict(raw_ids=[]),dict(executor_scored=1),
                           dict(server_ns=778),dict(traces=['IVFFlat candidate distance calls=1'])):
                write('empty_replies.jsonl',[dict(proof,**change)])
                seal()
                with self.assertRaises(ValueError):
                    list(a.window_rows(run,w,tmp))
