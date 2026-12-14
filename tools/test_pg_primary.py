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
