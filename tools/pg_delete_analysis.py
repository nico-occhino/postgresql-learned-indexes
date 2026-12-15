"""Raw-window admission and batch reductions for the primary-study analyzer (pg_primary_analysis.py).

Use with PYTHONPATH set to the repository root and tools. Only process the
primary side's input list. The estimators live in analyze_task43 and pg_secondary.
"""
import json
from pathlib import Path
import re

from native.dli.experiments import analyze_task43 as estimator
from pg_ivf_empty import GRID, REPLACES
from pg_primary_dispatch import digest, outpath, require, verify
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
GRIDS = dict(ivfflat=GRID, slmi=GRID, slmi4=GRID, e1=CANDIDATES, dli_best=CANDIDATES,
             cli=CANDIDATES, ccli=CANDIDATES,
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


def archive_path(run, root):
    """$OUT is the primary output directory, so input lists carry no user names."""
    return Path(run['dir'].replace('$OUT', str(root)))


def ints(row, key, S):
    value = row[key]
    require(isinstance(value, list) and len(value) == S and all(type(v) is int and v >= 0 for v in value),
            'invalid per-shard field ' + key)
    return value


def normalize(row, arm, measured, S=1, panel='test'):
    """Join only measured evidence. Retain the query, k, timing and exact zeros."""
    ids = row['ids']
    hits = row['recall30_g1']
    idx, executor = sum(ints(row, 'index_scored', S)), sum(ints(row, 'executor_scored', S))
    work, server = row['scored_total'], ints(row, 'shard_server_ns', S)
    ns = server[0] if S == 1 else row['client_elapsed_ns']
    require(type(row['batch']) is int and type(row['query']) is int and type(row['budget']) is int
            and row['arm'] == arm and row['S'] == S and row['set'] == panel
            and isinstance(ids, list) and all(type(i) is int and i > 0 for i in ids)
            and len(set(ids)) == len(ids) <= 30 and row['k_eff'] == 30
            and type(hits) is int and 0 <= hits <= len(ids) and min(server) > 0 and type(ns) is int and ns > 0
            and type(work) is int and work == idx + executor, 'invalid primary row')
    key = row['batch'], row['budget'], row['query']
    if key in measured:
        require(arm == 'ivfflat' and not ids and work == 0 and key[1] != GRID[-1]
                and ints(row, 'shard_scored', S) == [0] and ns == measured[key],
                'empty record does not match measured row')
    elif arm in ('slmi', 'slmi4') and not ids:
        # Author decision, primary/ANALYSIS_NOTE_2026-12-15.md: the driver checked the trace in the run.
        require(work == 0 and row.get('delta_scored') == 0 and key[1] != GRID[-1], 'unverified empty S-LMI reply')
    else:
        require(ids and work > 0, 'unverified empty or zero-work reply')
    if arm not in ('slmi', 'slmi4'):
        require(sum(ints(row, 'shard_scored', S)) == work, 'shard accounting')
    if arm == 'ivfflat':
        require(executor == len(ids), 'IVFFlat accounting')
    if arm != 'hnsw' and key[1] == GRIDS[arm][-1]:
        require(len(ids) == 30, 'incomplete exhaustive reply')
    return dict(budget=key[1], query=key[2], batch=key[0], k_eff=30, recall30_g1=hits,
                index_scored=idx, rerank_scored=executor, scored_total=work, elapsed_ns=ns,
                client_elapsed_ns=row.get('client_elapsed_ns'))


def window_rows(run, w, root):
    job = job_number(run['job'])
    amended = replacement(w['id'], job)
    arm, S = w['arm'], w['S']
    archive = archive_path(run, root)
    require(archive.name == outpath(archive.parent, w, job + '.pbs-m1.metacentrum.cz').name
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
            yield normalize(r, arm, measured, S, w['panel'])


def reduce_batch(grid):
    observation = estimator.observe(grid, 'elapsed_ns')
    at50 = snapshot((r for queries in grid.values() for r in queries.values()),
                    'fpg', panel_size=len(observation['ids']))  # elapsed_ns, local server timing
    return observation, at50
