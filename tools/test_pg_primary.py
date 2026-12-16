import json
from argparse import Namespace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from collections import defaultdict
from pg_primary_plan import make,simulate,eligible,group
from pg_primary_dispatch import command,quota,verify,stage_check,node_budget

class Primary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs=make()

    def test_queue_all(self):
        args=Namespace(nodes=106, reserve=0, queue_all=False)
        self.assertEqual(node_budget(args,106),0)
        args.queue_all=True
        free=node_budget(args,500)
        gates={w['id'] for w in self.jobs if w['first']}
        held=next(w for w in self.jobs if w['first'] and w['arm']=='ccli' and w['study']=='a14.3')
        ready=list(eligible(self.jobs,gates-{held['id']},set(),{held['id']},free))
        self.assertGreater(len(ready),106)
        self.assertFalse(any(w['id'] in gates or w['gate']==held['id'] for w in ready))
        args.reserve=1
        with self.assertRaises(ValueError):
            node_budget(args,0)

    def test_tiling(self):
        slots=defaultdict(list)
        for w in self.jobs:
            self.assertLessEqual(w['hours'],12)
            self.assertLessEqual(w['request_h'],22)
            self.assertLessEqual(1.5*w['hours'],w['request_h'])
            lo,hi=map(int,w['batches'].split(':'))
            for b in range(lo,hi):
                slots[w['stream'],b].append(tuple(map(int,w['queries'].split(':'))))
        self.assertEqual(len({w['stream'] for w in self.jobs}),112)
        self.assertEqual(len({w['id'] for w in self.jobs}),len(self.jobs))
        for w in self.jobs:
            for b in range(1 if w['study']=='a14.3' else 0,20 if w['study']=='w3' else 21):
                end=0
                for a,c in sorted(slots[w['stream'],b]):
                    self.assertEqual(a,end)
                    self.assertLess(a,c)
                    end=c
                self.assertEqual(end,1000)

    def test_release(self):
        first=list(eligible(self.jobs,set(),set(),set(),100))
        self.assertEqual(len(first),24)
        self.assertEqual(len(set(map(group,first))),24)
        done={j['id'] for j in first}
        failed=group(first[0])
        more=list(eligible(self.jobs,done,{failed},set(),60))
        self.assertNotIn(failed,map(group,more))
        self.assertEqual(sum(j['S'] for j in more),60)
        self.assertTrue(all(j['gate'] in done for j in more))
        self.assertLess(simulate(self.jobs,100),simulate(self.jobs,60))

    def test_placement(self):
        for j in self.jobs:
            cmd=command(j,Path('stage'),Path('out'),Path('root'),1)
            for cluster in ['halmir','zenon','turin']:
                self.assertIn('cl_'+cluster+'=False',cmd[2])
            if j['study']=='a14.3':
                self.assertIn('place=scatter:group=cluster',cmd)
                self.assertIn('cl_adan=True',cmd[2])
        with self.assertRaises(ValueError):
            command(dict(j,hours=15),Path('.'),Path('.'),Path('.'),1)

    def test_quota(self):
        def read(used,files):
            return quota(f'user,/storage/plzen1/home/user,{used},100 GB,120 GB,,{files},1000,1200,',
                         Path('/storage/plzen1/home/user'),1)
        read('89 GB',850)
        for v in [('90 GB',1),('5 GB',851),('-',5),('NaN GB',1)]:
            with self.assertRaises(ValueError):read(*v)

    def test_guards(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            (p/'FAILED.json').touch()
            with self.assertRaises(ValueError):verify(p,self.jobs[0])
            (p/'inputs.sha256').write_text('tampered')
            with self.assertRaises(ValueError):stage_check(p,{'sha256':'bad'},p,'pg_primary.pbs')


class Recovery(unittest.TestCase):
    def test_exact_replacement(self):
        from pg_recovery_20261215 import CUTS, recovery, diagnostic
        v2 = {w['id']:w for w in make()}
        v3 = {w['id']:w for w in recovery()}
        self.assertEqual(len(recovery()),len(v3))
        self.assertEqual(set(v2)-set(v3),set(CUTS))
        for k in set(v2)&set(v3):
            self.assertEqual(v2[k],v3[k])
        expected = set()
        for k in CUTS:
            w = v2[k]
            for b in range(*map(int,w['batches'].split(':'))):
                expected.add((w['stream'],f'{b}:{b+1}',w['queries'],w['gate']))
        fresh = [w for k,w in v3.items() if k not in v2]
        self.assertEqual(len(fresh),12)
        self.assertEqual({(w['stream'],w['batches'],w['queries'],w['gate']) for w in fresh},expected)
        for w in fresh+diagnostic():
            self.assertLessEqual(w['hours'],12)
            self.assertLessEqual(w['request_h'],22)
            self.assertGreaterEqual(w['request_h'],1.5*w['hours'])
            self.assertIn('WINDOW='+w['id'],','.join(command(w,Path('/s'),Path('/o'),Path('/r'),1)))
        diag, = diagnostic()
        self.assertNotIn(diag['id'],v3)
        self.assertEqual((diag['dataset'],diag['batches'],diag['queries']),('llama-128-ip','17:18','805:806'))

    def test_named_pair(self):
        from pg_recovery_20261215 import DROPS, recovery
        from pg_primary_dispatch import named_retries
        jobs = {w['id']:w for w in recovery()}
        events = {k:dict(status='failed',job=v) for k,v in DROPS.items()}
        self.assertEqual(len(named_retries(events,jobs,DROPS)),2)
        k = next(iter(events))
        events[k]['job']='unexpected'
        self.assertEqual(named_retries(events,jobs,DROPS),[])
        for state in ('reserved','cut','stopping'):
            events[k]['status']=state
            self.assertEqual(named_retries(events,jobs,DROPS),[])

    def test_replacement_placement(self):
        from pg_recovery_20261215 import DROPS, recovery
        w=next(w for w in recovery() if w['id'] in DROPS and w['S']==2)
        paths=[Path('/s'),Path('/o'),Path('/r')]
        cmd=command(w,*paths,2,replacement_vnodes=['adan38','adan39'])
        self.assertIn('place=scatter:group=cluster',cmd)
        for node,chunk in zip(['adan38','adan39'],cmd[2].split('+'),strict=True):
            for token in ('vnode='+node,'cl_adan=True','cl_zenon=False','cl_halmir=False',
                          'cl_turin=False','mem=96gb','ncpus=8','cpu_vendor=amd','scratch_ssd=100gb'):
                self.assertIn(token,chunk)
        for nodes in [[],['adan42','adan39'],['adan38']*2,['adan38','other']]:
            with self.assertRaises(ValueError):
                command(w,*paths,2,replacement_vnodes=nodes)

    def test_avoided_node(self):
        from pg_recovery_20261215 import DROPS, recovery
        w=next(w for w in recovery() if w['id'] in DROPS and w['S']==2)
        paths=[Path('/s'),Path('/o'),Path('/r')]
        plain,avoid=command(w,*paths,3),command(w,*paths,3,avoid_vnode='adan42')
        self.assertEqual(avoid[2],plain[2]+':vnode=^adan42')
        self.assertEqual(avoid[:2]+avoid[3:],plain[:2]+plain[3:])
        for attempt,kw in [(1,dict(avoid_vnode='adan42')),(2,dict(avoid_vnode='elmu1')),
                           (2,dict(avoid_vnode='adan42',replacement_vnodes=['adan38','adan39']))]:
            with self.assertRaises(ValueError):
                command(w,*paths,attempt,**kw)


class EmptyCounts(unittest.TestCase):
    def test_count_evidence(self):
        from pg_ivf_empty import validate, GRID, REPLACES
        self.assertEqual(len(REPLACES),10)
        self.assertTrue(set(REPLACES)<={j['id'] for j in make()})
        self.assertNotIn('26516310',REPLACES.values())
        cfg=dict(arm='ivfflat',grid=GRID,empty_ivf_20261215=True,
                 eval_batches=[4],query_start=3,query_end=4)
        counts=[dict(batch=4,budget=k,warmup=int(k==1),measured=int(k==1)) for k in GRID]
        empty=dict(arm='ivfflat',batch=4,query=3,budget=1,raw_ids=None,
                   raw_distances=None,traces=['IVFFlat candidate distance calls=0'],
                   executor_scored=0,server_ns=100)
        measured=dict(empty,phase='measured')
        rows=[dict(batch=4,query=3,budget=k,ids=[] if k==1 else [5],
                   scored_total=0 if k==1 else 2,shard_scored=[0],index_scored=[0],
                   executor_scored=[0],k_eff=30,recall30_g1=0) for k in GRID]
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            (p/'empty_counts.json').write_text(json.dumps(counts))
            (p/'rows.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
            audit=p/'empty_replies.jsonl'
            audit.write_text(json.dumps(dict(empty,phase='warmup'))+'\n'+json.dumps(measured))
            self.assertEqual(validate(p,cfg),counts)
            for broken in ([],[measured,measured],[dict(measured,traces=[])],
                           [dict(measured,raw_ids=[5])],[dict(measured,budget=10000)]):
                audit.write_text(''.join(json.dumps(r)+'\n' for r in broken))
                with self.assertRaises(ValueError):
                    validate(p,cfg)

    def test_partial_report(self):
        import hashlib
        from pg_ivf_empty_report import report
        from pg_ivf_empty import GRID, REPLACES
        key=next(iter(REPLACES))
        w=dict(study='w4',workload='W4',arm='ivfflat',id=key,batches='4:5',queries='0:1000')
        event=dict(job='123.pbs',status='resume',attempt=2)
        self.assertEqual(next(report([w],{key:event}))[4:6],('pending','pending'))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/('pg-primary-'+key+'-123.pbs')
            (root/'ivfflat').mkdir(parents=True)
            data=json.dumps([dict(batch=4,budget=k,measured=int(k==1),warmup=int(k==1))
                             for k in GRID]).encode()
            (root/'ivfflat/empty_counts.json').write_bytes(data)
            manifest=(hashlib.sha256(data).hexdigest()+'  ./ivfflat/empty_counts.json\n').encode()
            (root/'SHA256SUMS').write_bytes(manifest)
            event.update(out=tmp,status='passed',detail=hashlib.sha256(manifest).hexdigest())
            rows=list(report([w],{key:event}))
            self.assertEqual(rows[0][4:6],(1,1))
            self.assertEqual(rows[-1][4:6],(0,0))
            (root/'ivfflat/empty_counts.json').write_bytes(b'[]')
            with self.assertRaises(ValueError):
                list(report([w],{key:event}))


class LaterCuts(unittest.TestCase):
    def test_splits_keep_coverage(self):
        from pg_recovery_20261215_agnews import make as agnews
        from pg_recovery_20261215_cuts import make as later
        old = {w['id']:w for w in agnews()}
        k = 'w3-anchor-W3-20261205-ids-slmi-1-b16-20-q0-1000'
        c = 'a9-dreams-W1-20261206-test-cli-1-b18-20-q0-1000'
        new = {w['id']:w for w in later({k:('1',4.96,3.6), c:('2',0.5,7.6)})}
        self.assertEqual(set(old)-set(new),{k,c})
        for x in set(old)&set(new):
            self.assertEqual(old[x],new[x])
        for cut,count in ((k,4),(c,2)):
            fresh = [w for x,w in new.items() if x not in old and w['stream']==old[cut]['stream']]
            self.assertEqual(len(fresh),count)
            batches = sorted(b for w in fresh for b in range(*map(int,w['batches'].split(':'))))
            self.assertEqual(batches,list(range(*map(int,old[cut]['batches'].split(':')))))
            for w in fresh:
                self.assertEqual(w['queries'],old[cut]['queries'])
                self.assertFalse(w['first'])
                command(w,Path('/s'),Path('/o'),Path('/r'),1)  # enforces the 12 h and 22 h limits
