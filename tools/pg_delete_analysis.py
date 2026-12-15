"""W4/W5 raw-window admission and batch reductions for the PostgreSQL analyzer.

Use with PYTHONPATH set to the repository root and tools. Only process the
primary side's input list. The estimators live in analyze_task43 and pg_secondary.
"""
from collections import defaultdict
import json
import re

from native.dli.experiments import analyze_task43 as estimator
from pg_ivf_empty import GRID, REPLACES
from pg_primary_dispatch import digest, require, verify
from pg_recovery_20261215 import recovery
from pg_secondary import snapshot

# Exact attempt-2 receipts from the 15 December dispatch ledger, by original job.
ATTEMPT2 = {
    '26516056': '26532238', '26516033': '26532239', '26516309': '26532240',
    '26516019': '26532241', '26516011': '26532242', '26516009': '26532243',
    '26511683': '26532244', '26516071': '26532245', '26516057': '26532246',
    '26516034': '26532247',
}
CANDIDATES = [1000, 2000, 3500, 5000, 7000, 10000, 14000, 20000, 28000, 40000,
              50000, 56000, 80000, 113000, 160000, 226000, 320000, 2000000]
GRIDS = dict(ivfflat=GRID, slmi=GRID, e1=CANDIDATES, dli_best=CANDIDATES,
             hnsw=[30,45,64,90,128,181,256,362,512,724,1000])


def job_number(job):
    require(isinstance(job, str) and re.fullmatch(r'[0-9]+(?:\.pbs-m1(?:\.metacentrum\.cz)?)?', job),
            'invalid PBS job')
    return job.split('.')[0]


def replacement(window, job):
    original = REPLACES.get(window)
    if original:
        require(ATTEMPT2[original] == job, 'wrong IVFFlat attempt')
        return True
    require(job not in ATTEMPT2 and job not in ATTEMPT2.values(), 'wrong IVFFlat window')
    return False


def scalar(row, key):
    value = row[key]
    require(isinstance(value, list) and len(value) == 1 and type(value[0]) is int and value[0] >= 0,
            'invalid single-shard field ' + key)
    return value[0]


def normalize(row, arm, measured):
    """Join only measured evidence. Retain the query, k, timing and exact zeros."""
    ids = row['ids']
    hits = row['recall30_g1']
    idx, executor = scalar(row, 'index_scored'), scalar(row, 'executor_scored')
    work, ns = row['scored_total'], scalar(row, 'shard_server_ns')
    require(type(row['batch']) is int and type(row['query']) is int and type(row['budget']) is int
            and row['arm'] == arm and row['S'] == 1 and row['set'] == 'test'
            and isinstance(ids, list) and all(type(i) is int and i > 0 for i in ids)
            and len(set(ids)) == len(ids) <= 30 and row['k_eff'] == 30
            and type(hits) is int and 0 <= hits <= len(ids) and ns > 0
            and type(work) is int and work == idx + executor, 'invalid primary row')
    key = row['batch'], row['budget'], row['query']
    if key in measured:
        require(arm == 'ivfflat' and not ids and work == 0 and key[1] != GRID[-1]
                and scalar(row, 'shard_scored') == 0 and ns == measured[key],
                'empty record does not match measured row')
    else:
        require(ids and work > 0, 'unverified empty or zero-work reply')
    if arm == 'ivfflat':
        require(scalar(row, 'shard_scored') == work and executor == len(ids), 'IVFFlat accounting')
    if arm == 'ivfflat' and key[1] == GRID[-1]:
        require(len(ids) == 30, 'incomplete exhaustive reply')
    return dict(budget=key[1], query=key[2], batch=key[0], k_eff=30, recall30_g1=hits,
                index_scored=idx, rerank_scored=executor, scored_total=work, elapsed_ns=ns)


def window_rows(run, w, root):
    job = job_number(run['job'])
    amended = replacement(w['id'], job)
    arm = w['arm']
    archive = estimator.resolve(run['dir'], root)
    require(archive.name == f"pg-primary-{w['id']}-{job}.pbs-m1.metacentrum.cz"
            and str(run['build']) == '26336463' and run['grid'] == GRIDS[arm]
            and all(run[k] == w[k] for k in ('workload','arm','seed','panel','S','batches','queries')),
            'window identity mismatch')
    require(digest(archive/'SHA256SUMS') == run['sha256sums_sha256'], 'manifest pin')
    # Includes completion, exhaustive gates and the per-phase audit/count cross-check.
    require(verify(archive, w) == run['sha256sums_sha256'], 'changed archive')
    cfg = json.loads((archive/f'config-{arm}.json').read_text())
    require(cfg['grid'] == GRIDS[arm] and cfg.get('empty_ivf_20261215', False) is amended,
            'grid or amendment scope')
    measured = {}
    if amended:
        with (archive/arm/'empty_replies.jsonl').open() as f:
            for a in map(json.loads, f):
                require(a['S'] == 1 and a['set'] == 'test' and type(a['server_ns']) is int,
                        'invalid empty evidence identity')
                if a['phase'] == 'measured':
                    measured[a['batch'], a['budget'], a['query']] = a['server_ns']
    with (archive/arm/'rows.jsonl').open() as f:
        for r in map(json.loads, f):
            require(r['batch'] in cfg['eval_batches'] and r['budget'] in GRIDS[arm]
                    and cfg['query_start'] <= r['query'] < cfg['query_end'], 'out-of-window row')
            yield normalize(r, arm, measured)


def reduce_batch(grid):
    observation = estimator.observe(grid, 'elapsed_ns')
    at50 = snapshot((r for queries in grid.values() for r in queries.values()),
                    'fpg', panel_size=len(observation['ids']))  # elapsed_ns, local server timing
    return observation, at50


def analyze_arm(inputs, root, workload, arm):
    """Require the full frozen panel. Keep batch zero separate from inference."""
    require(inputs['complete'] is True and workload in ('W4','W5') and arm in GRIDS, 'scope')
    expected = {(w['batches'],w['queries']): w for w in recovery()
                if w['workload'] == workload and w['arm'] == arm}
    batches = defaultdict(lambda: defaultdict(dict))
    for run in inputs['runs']:
        if job_number(run['job']) in ATTEMPT2:
            continue  # Exclude original attempts before opening any archive.
        if (run['workload'],run['arm']) != (workload,arm):
            continue
        w = expected.pop((run['batches'],run['queries']), None)
        require(w is not None, 'duplicate or unknown window')
        for row in window_rows(run, w, root):
            estimator.put(batches, row['batch'], row['budget'], row['query'], row, workload)
    require(not expected and set(batches) == set(range(21)), 'incomplete window coverage')
    for grid in batches.values():
        require(sorted(grid) == GRIDS[arm] and all(sorted(q) == list(range(1000)) for q in grid.values()),
                'incomplete query coverage')
    baseline = reduce_batch(batches.pop(0))
    reduced = {b: reduce_batch(batches.pop(b)) for b in estimator.BATCHES}
    return baseline, {b:r[0] for b,r in reduced.items()}, {b:r[1] for b,r in reduced.items()}
