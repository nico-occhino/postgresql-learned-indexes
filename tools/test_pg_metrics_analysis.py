"""Part A analysis on synthetic windows. No real data."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import pg_metrics_analysis as m
import pg_primary_analysis as a
from pg_metrics_plan import make
from test_pg_primary_analysis import synthetic_rows

PLAN = make()


def runs():
    return [dict({k: w[k] for k in ('dataset', 'workload', 'arm', 'seed', 'panel', 'S', 'batches', 'queries')},
                 window=w['id'], job='1', build=m.BUILD, grid=m.GRIDS[w['arm']], metric=m.METRIC[w['dataset']],
                 dir=f"$OUT/pg-metrics-{w['id']}-1.pbs-m1.metacentrum.cz") for w in m.windows(PLAN)]


class PartA(unittest.TestCase):
    def test_families(self):
        rows = [r[4] for r in m.contrasts()]
        self.assertEqual(len(rows), 20)
        self.assertEqual(sum(r['family'] == 'A9-A' for r in rows), 4)
        self.assertEqual({r['family_size'] for r in rows}, {14, 56})
        # the same comparisons, rules and sizes as a frozen cosine dataset, under the new dataset names
        cosine = 'arxiv-nomic-768-normalized'
        frozen = [str(r) for r in a.contrasts('a9') if r[4]['dataset'] == cosine and r[4]['family'] != 'A9-C']
        for dataset in m.METRIC:
            mine = [str(r).replace(dataset, cosine) for r in m.contrasts() if r[4]['dataset'] == dataset]
            self.assertEqual(sorted(mine), sorted(frozen))

    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(a, 'RESAMPLES', 20), \
             mock.patch.object(m, 'window_rows', synthetic_rows):
            for w in m.windows(PLAN):
                d = Path(tmp)/f"pg-metrics-{w['id']}-1.pbs-m1.metacentrum.cz"/w['arm']
                d.mkdir(parents=True)
                (d/'batches.jsonl').write_text(''.join(json.dumps(dict(batch=b, live_sha256_u32le=f'h{b}',
                    maintenance_seconds=b+.5))+'\n' for b in range(int(w['batches'].split(':')[1]))))
            out = m.analyze(dict(study='a9-metrics', complete=True, runs=runs()), PLAN, Path(tmp))
            with self.assertRaises(ValueError):
                m.analyze(dict(study='a9-metrics', complete=True, runs=runs()[1:]), PLAN, Path(tmp))
        self.assertEqual((len(out['per_arm']), len(out['baseline']), len(out['comparisons'])), (16, 16, 20))
        for r in out['comparisons']:
            x, y = (f"{r['dataset']}/{r['workload']}/20261206/test/1/{arm}" for arm in (r['X'], r['Y']))
            key = {'work': 'W', 'latency': 'L_ns'}[r['metric']]
            total = [sum(out['per_arm'][s][str(b)][key] for b in r['batches']) for s in (x, y)]
            self.assertAlmostEqual(r['R'], total[0]/total[1], places=12)
            self.assertEqual(r['eligible'], 20)

    def test_identity(self):
        w = m.windows(PLAN)[0]
        bad = dict(runs()[0], metric='cosine')
        with self.assertRaises(ValueError):
            next(m.window_rows(bad, w, Path('/x')))


if __name__ == '__main__':
    unittest.main()
