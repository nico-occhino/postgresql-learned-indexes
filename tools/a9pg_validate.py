"""Read-only admission checks for pinned A9 plans. No benchmark queries."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np


def require(ok, label):
    if not ok:
        raise ValueError(label)


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(4 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def manifest(root, pins, key):
    path = root / key
    require(digest(path) == pins[key], key)
    obj = json.loads(path.read_text())
    for name, expected in obj['files'].items():
        require(digest(path.parent / name) == expected, name)
    return obj


def replay(folder, plan, n, nq):
    live = np.zeros(n + 1, dtype=bool)
    seen = live.copy()
    require(len(plan['batches']) == 21, 'snapshot count')
    for b, batch in enumerate(plan['batches']):
        require(batch['index'] == b, 'batch order')
        for action in ('insert', 'delete'):
            name = f'batch_{b:02d}/{action}.u32'
            ids = np.fromfile(folder / name, '<u4')
            require(len(ids) == batch[action + 's'] == len(np.unique(ids)), name)
            require(np.all((ids > 0) & (ids <= n)), name)
            if action == 'insert':
                require(not seen[ids].any(), name)
                seen[ids] = live[ids] = True
            else:
                require(live[ids].all(), name)
                live[ids] = False
        active = np.flatnonzero(live).astype('<u4')
        require(len(active) == batch['live_count'] and
                hashlib.sha256(active.tobytes()).hexdigest() == batch['live_sha256'], f'live {b}')
        panel = batch['sets']['test']
        require(panel['n'] == nq and panel['queries'] == 'test.queries.f32', 'panel')
        gold = np.fromfile(folder / panel['stored_gold'], '<u8').reshape(nq, 30)
        ties = np.fromfile(folder / panel['tie'], '<u8')
        off = np.fromfile(folder / panel['tie_offsets'], '<u8').astype(np.int64)
        require(len(off) == nq + 1 and off[0] == 0 and off[-1] == len(ties)
                and np.all(np.diff(off) >= 30), 'tie offsets')
        require(np.all(ties <= n) and live[ties].all(), 'dead tie')
        for i, row in enumerate(gold):
            group = ties[off[i]:off[i+1]]
            require(len(set(row)) == 30 and set(row).issubset(group), 'gold membership')
    require(seen.sum() == n, 'incomplete stream')


def sql_check(dim, metric):
    op, expected = {'cosine': ('<=>', 1), 'dot': ('<#>', -1), 'euclid': ('<->', 1)}[metric]
    x = '[1' + ',0' * (dim - 1) + ']'
    y = '[0,1' + ',0' * (dim - 2) + ']' if metric == 'cosine' else x
    if metric == 'euclid':
        y = '[2' + ',0' * (dim - 1) + ']'
    sql = f"""CREATE EXTENSION IF NOT EXISTS dli CASCADE;
    SELECT ('{x}'::halfvec({dim}) {op} '{y}'::halfvec({dim})) = {expected}
      AND EXISTS (SELECT FROM pg_opclass c JOIN pg_am a ON c.opcmethod=a.oid
        WHERE a.amname='dli' AND c.opcname='dli_halfvec_cosine_ops');"""
    out = subprocess.check_output(['psql', '-XqAt', '-v', 'ON_ERROR_STOP=1', '-d', 'postgres'],
                                  input=sql, text=True)
    require(out.strip() == 't', 'halfvec or DLI registration')


def validate(root, pin_file, dataset):
    pins = dict(reversed(line.split()) for line in pin_file.read_text().splitlines())
    meta = manifest(root, pins, f'data/{dataset}/meta.json')
    n, dim, metric = meta['n'], meta['d'], meta['metric']
    require(meta['name'] == dataset and meta['queries'] == 1000, 'metadata')
    for name, count, size in [('corpus.f16', n, 2), ('queries.f32', 1000, 4)]:
        require((root / 'data' / dataset / name).stat().st_size == count * dim * size, name)
    sql_check(dim, metric)
    for wl, scenario in [('W1', 'insert_only'), ('W2', 'constant_r')]:
        key = f'plans/{dataset}-{wl}/plan.json'
        plan = manifest(root, pins, key)
        require([plan[k] for k in ('dataset', 'metric', 'dim', 'rows', 'scenario', 'seed')]
                == [dataset, metric, dim, n, scenario, 20261206], key)
        require(plan['files']['test.queries.f32'] == meta['files']['queries.f32'], 'test identity')
        replay((root / key).parent, plan, n, 1000)
    print(json.dumps(dict(dataset=dataset, metric=metric, dim=dim, rows=n, snapshots=42,
                          validation='PASS', native_metric_pending=metric != 'cosine')))


if __name__ == '__main__':
    validate(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
