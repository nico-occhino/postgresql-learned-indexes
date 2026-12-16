"""Non-primary calibration. Two snapshots using validation or synthetic queries only."""
import json
from pathlib import Path
import sys
import numpy as np
import psycopg
from native.dli.experiments.task43_dpg import run_arm
from native.dli.experiments.task43_plan_io import CheckedPlan
from native.dli.experiments.temporal_quality import sha256

DOC = Path(__file__).resolve().parents[1] / 'docs/research/task43'
CANDIDATES = [1000, 2000, 3500, 5000, 7000, 10000, 14000, 20000, 28000, 40000, 50000,
              56000, 80000, 113000, 160000, 226000, 320000, 2000000]
HNSW = [30, 45, 64, 90, 128, 181, 256, 362, 512, 724, 1000]


def pins(path):
    return dict(reversed(l.split()) for l in path.read_text().splitlines())


class Calibration:
    def __init__(self, base, dim):
        self.base = base
        self.plan = json.loads(json.dumps(base.plan))
        self.queries = np.random.default_rng(20261213).standard_normal((4, dim)).astype('<f4').tobytes()
        for b in self.plan['batches']:
            b['sets']['synthetic'] = dict(n=4, queries='synthetic')

    def read(self, name):
        return self.queries if name == 'synthetic' else self.base.read(name)


def inputs(root, stream, arm, *, primary=False):
    if stream.startswith(('W3-', 'W4-', 'W5-')):
        if arm not in ('e1', 'dli_best', 'hnsw', 'ivfflat') and not (primary and arm=='slmi'):
            raise ValueError('unexpected stream arm')
        rel = stream + '/plan.json'
        checked = CheckedPlan(root / 'final-benchmark-20261126/plans' / rel,
                              pins(DOC / 'stream_plans.sha256')[rel])
        corpus = root / 'results/sisap23-matched-final-20261028-01/corpus.f16le'
        expected = 'f5868d6e002a6e73aea47491ee040a70a151406fe9e4552292428e2bfe0616e5'
        dim = 768
        panel = 'ids_val' if stream.startswith('W3-') else 'val'
    else:
        if arm not in ('e1', 'dli_best', 'hnsw', 'cli', 'ccli') and not (primary and arm=='slmi4'):
            raise ValueError('unexpected A9 arm')
        namespace = root / 'a9-20261130'
        dataset, wl = stream.rsplit('-', 1)
        key = f'data/{dataset}/meta.json'
        source = pins(DOC / 'a9pg/inputs-a9.sha256')
        if sha256(namespace / key) != source[key]:
            raise ValueError('unknown data')
        meta = json.loads((namespace / key).read_text())
        expected_metric = {'agnews-mxbai-1024-euclidean':'euclid','llama-128-ip':'dot'}.get(dataset,'cosine')
        if (wl not in ('W1','W2') or meta['metric'] != expected_metric or
                (expected_metric!='cosine' and not (primary and arm in ('hnsw','e1','dli_best','slmi4')))):
            raise ValueError('pending native metric or workload')
        rel = f'plans/{stream}/plan.json'
        dim, panel = meta['d'], 'synthetic'
        checked = CheckedPlan(namespace / rel, source[rel])
        if not primary:
            checked = Calibration(checked, dim)
        corpus, expected = namespace / 'data' / dataset / 'corpus.f16', meta['files']['corpus.f16']
    if sha256(corpus) != expected:
        raise ValueError('corpus hash')
    n = checked.plan['rows']
    vectors = np.memmap(corpus, mode='r', dtype='<f2').reshape(-1, dim)[:n]
    if len(vectors) != n:
        raise ValueError('short corpus')
    return checked, vectors, panel


def pilot(checked, vectors, panel, arm, socket, output):
    cfg = dict(arm=arm, set=panel, threads=4, last_batch=1, eval_batches=[0, 1], queries=4,
               matched_cleanup=True, changing_panel=panel == 'ids_val', ivfflat_lists=316,
               grid={'hnsw': HNSW, 'ivfflat': [1,2,4,8,16,32,64,128,256,316]}.get(arm,CANDIDATES))
    z = np.zeros(len(vectors), dtype=np.int32)
    gates = run_arm(cfg, checked, vectors, z, z, [dict(address=socket, port=5432)], '',
                    psycopg.connect, output)
    if (gates['membership'] != 2 or gates['accounting'] != 8 * len(cfg['grid'])
            or gates['global_oracle_independent'] != 8 or gates['named_plans'] != 2 * len(cfg['grid'])
            or (arm != 'hnsw' and gates['exhaustive_global'] != 8)):
        raise ValueError(gates)
    (output / 'pilot.json').write_text(json.dumps(dict(gates=gates, config=cfg, primary=False)))


if __name__ == '__main__':
    root, stream, arm, socket, out = sys.argv[1:]
    pilot(*inputs(Path(root), stream, arm), arm, socket, Path(out))
