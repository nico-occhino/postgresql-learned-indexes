import json
from pathlib import Path
import tempfile
import unittest
import zlib
from unittest import mock

import numpy as np
import pg_delete_analysis as rows
import pg_primary_analysis as a
import pg_primary_inputs as inputs
from pg_primary_dispatch import digest, outpath
from pg_recovery_20261215_agnews import make

PLAN = make()


def run_of(w, job='1'):
    return dict(w, job=job, dir='$OUT/'+outpath(Path('/x'), w, job+'.pbs-m1.metacentrum.cz').name, build=26336463,
                grid=a.GRIDS[w['arm']])


def runs(study):
    return dict(study=study, complete=True, runs=[run_of(w) for w in a.needed(PLAN, study)])


def raw(w, b, q, k, rng):
    """Synthetic reply: hits and work grow with the knob, with paired query noise."""
    S, position = w['S'], a.GRIDS[w['arm']].index(k) / (len(a.GRIDS[w['arm']])-1)
    hits = 30 if position == 1 else int(min(30, max(1, 18 + 14*position + rng.integers(-2,3))))
    index, executor = [500 + int(90000*position) + q % 7]*S, [30]*S
    ns = [1000 + int(1e6*position) + q]*S
    r = dict(arm=w['arm'], S=S, batch=b, set=w['panel'], query=q, budget=k, k_eff=30, recall30_g1=hits,
             ids=list(range(1,31)), index_scored=index, executor_scored=executor,
             scored_total=sum(index)+sum(executor), shard_server_ns=ns)
    if w['arm'] in ('slmi','slmi4'):
        r['delta_scored'] = 0
    else:
        r.update(shard_scored=[i+e for i,e in zip(index,executor)], client_elapsed_ns=ns[0]+50)
    return r


def synthetic_rows(run, w, root):
    rng = np.random.default_rng(zlib.crc32(w["id"].encode()))
    low, high = map(int, w['batches'].split(':'))
    q, r = map(int, w['queries'].split(':'))
    for b in range(low, high):
        for query in range(q, r):
            for k in a.GRIDS[w['arm']]:
                yield rows.normalize(raw(w, b, query, k, rng), w['arm'], {}, w['S'], w['panel'])


def write_batches(out, study):
    for w in a.needed(PLAN, study):
        d = out/Path(run_of(w)['dir']).name/w['arm']
        d.mkdir(parents=True)
        (d/'batches.jsonl').write_text(''.join(json.dumps(dict(batch=b, live_sha256_u32le=f'h{b}',
            maintenance_seconds=b+.5))+'\n' for b in range(int(w['batches'].split(':')[1]))))


class Families(unittest.TestCase):
    def test_sizes(self):
        """Declared denominators. A9 keeps the rows of the two datasets without a cosine arm in its sizes."""
        count = lambda study, family: sum(i[4]['family'] == family for i in a.contrasts(study))
        self.assertEqual([count('w3-w5',f) for f in ('W3-W5-A','W3-W5-B')], [8,48])  # 5 and 30, W3 at two seeds
        self.assertEqual([count('a9',f) for f in ('A9-A','A9-B','A9-C')], [10,40,70])  # 14 and 56 less two datasets
        self.assertEqual(count('a14.3','D-CLI'), 16)
        for study in a.SCOPE:
            items = a.contrasts(study)
            self.assertEqual(len({json.dumps(i[4],sort_keys=True) for i in items}), len(items))
            known = {a.series(w) for w in a.needed(PLAN, study)}
            for rule, X, Y, metric, label in items:
                self.assertTrue({X,Y} <= known)
                self.assertEqual(rule is None, label['workload'] in ('W4','W5'))
                self.assertEqual(label['exploratory'], 'ccli' in (label['X'],label['Y']))

    def test_replication(self):
        base = dict(dataset='anchor', workload='W3', panel='mq', X='x', Y='y', metric='work')
        for pair, expected in ((('worse','worse'),True), (('worse','better'),False), (('inconclusive',)*2,False),
                               (('not supported',)*2,True), (('not decidable (upper bound)',)*2,False)):
            r, = a.replication([dict(base, seed=s, decision=d) for s,d in zip((20261205,20261201),reversed(pair))])
            self.assertEqual((r['decisions'],r['replicated']), (list(pair),expected))


class Admission(unittest.TestCase):
    def test_complete_windows_only(self):
        for study in a.SCOPE:
            data = runs(study)
            self.assertEqual(sum(map(len, a.admit(data, PLAN, study).values())), len(data['runs']))
            for bad in (dict(data, runs=data['runs'][1:]), dict(data, runs=data['runs']+data['runs'][:1]),
                        dict(data, complete=False), dict(data, study='other')):
                with self.assertRaises(ValueError):
                    a.admit(bad, PLAN, study)
        data = runs('w3-w5')
        data['runs'][0]['job'] = '26516056'
        with self.assertRaisesRegex(ValueError, 'original failed'):
            a.admit(data, PLAN, 'w3-w5')

    def test_llama_w1_only(self):
        left = {w['stream'] for w in PLAN if w['study'] == 'a9'} - {w['stream'] for w in a.needed(PLAN,'a9')}
        self.assertEqual(left, {a.LLAMA})

    def test_static_empty(self):
        w = next(w for w in PLAN if w['arm'] == 'slmi')
        r = raw(w, 1, 5, 1, np.random.default_rng(0))
        empty = dict(r, ids=[], recall30_g1=0, scored_total=0, index_scored=[0], executor_scored=[0])
        out = rows.normalize(empty, 'slmi', {}, 1, w['panel'])
        self.assertEqual((out['recall30_g1'],out['scored_total'],out['elapsed_ns']), (0,0,r['shard_server_ns'][0]))
        for change in (dict(recall30_g1=1), dict(delta_scored=2), dict(scored_total=4,index_scored=[4]),
                       dict(budget=10000), dict(shard_server_ns=[0]), dict(k_eff=0)):
            with self.assertRaises(ValueError):
                rows.normalize(dict(empty, **change), 'slmi', {}, 1, w['panel'])
        with self.assertRaises(ValueError):  # a reply with rows still needs work
            rows.normalize(dict(empty, ids=[1]), 'slmi', {}, 1, w['panel'])

    def test_distributed_row(self):
        w = next(w for w in PLAN if w['study'] == 'a14.3' and w['S'] == 4 and w['arm'] == 'cli')
        r = raw(w, 1, 5, 1000, np.random.default_rng(0))
        out = rows.normalize(r, 'cli', {}, 4, 'test')
        self.assertEqual((out['elapsed_ns'],out['scored_total']), (r['client_elapsed_ns'],4*530+4*5))
        for change in (dict(S=2), dict(shard_scored=[1]*4), dict(shard_server_ns=[1,1,1]), dict(client_elapsed_ns=0)):
            with self.assertRaises(ValueError):
                rows.normalize(dict(r, **change), 'cli', {}, 4, 'test')


class Coverage(unittest.TestCase):
    def test_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            w = a.needed(PLAN,'a9')[0]
            events = [dict(id=w['id'],status=s,job=j,attempt=n,detail=d) for s,j,n,d in
                      (('reserved','pending',1,'p1'),('cut','11',1,'exit=-29'),('reserved','pending',2,'p2'),('passed','12',2,''))]
            (state/'a9.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in events))
            last, stage, rejected = inputs.ledger(state)
            self.assertEqual((last[w['id']]['job'],stage[w['id'],2],[e['job'] for e in rejected]), ('12','p2',['11']))
            counts, missing = inputs.coverage(PLAN, last)
            self.assertEqual(len(missing), len(PLAN)-1)
            with self.assertRaisesRegex(ValueError, 'a9 incomplete'):
                inputs.build('a9', PLAN, state, state, state, {}, 'x')


class EndToEnd(unittest.TestCase):
    def check(self, study):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(a,'window_rows',synthetic_rows), \
             mock.patch.object(a,'RESAMPLES',20):
            write_batches(Path(tmp), study)
            out = a.analyze(study, runs(study), PLAN, Path(tmp))
        json.dumps(out, allow_nan=False)
        self.assertEqual(len(out['comparisons']), len(a.contrasts(study)))
        for (rule,X,Y,metric,label), r in zip(a.contrasts(study), out['comparisons']):
            self.assertEqual({k:r[k] for k in label}, label)
            self.assertEqual(r['eligible'], 20)
            self.assertEqual('index_only' in r, metric == 'work')
            if rule is None:
                self.assertEqual(r['decision'], 'descriptive')
            key = {'work':'W','latency':'L_ns'}[metric]  # ratio of sums over used batches, recomputed from per_arm
            x, y = (sum(out['per_arm'][s][str(b)][key] for b in r['batches']) for s in (X,Y))
            self.assertAlmostEqual(r['R'], x/y, places=12)
        return out

    def test_distributed(self):
        out = self.check('a14.3')
        self.assertEqual(len(out['per_arm']), 8)
        self.assertEqual(set(out['per_arm']['anchor/W1/20261201/test/2/cli']), {str(b) for b in range(1,21)})

    @unittest.skipUnless(__import__('os').environ.get('SLOW'), 'about 70 series; set SLOW=1')
    def test_single_server(self):
        out = self.check('w3-w5')
        self.assertEqual(set(out['per_arm']['anchor/W3/20261201/mq/1/e1']), {str(b) for b in range(20)})
        self.assertEqual(len(out['replication']), 21)
        self.assertEqual(len(out['fixed_work']), 10)
        self.assertEqual(len(out['baseline']), 10)
        out = self.check('a9')
        self.assertEqual(len(out['unavailable']), 21)
        self.assertEqual(len(out['per_arm']), 63)


if __name__ == '__main__':
    unittest.main()
