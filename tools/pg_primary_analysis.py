"""Primary-side analysis of W3-W5-PG, A9-PG and A14.3-PG. One run per study, complete inputs only.

    PYTHONPATH=REPO:REPO/tools python3 -B tools/pg_primary_analysis.py STUDY --plan WINDOWS.json --out-root OUT
        --inputs INPUTS.json --output RESULT.json [--workers 8]

Protocol: docs/research/task43/primary/FREEZE_2026-12-13.md with its dated amendments and ANALYSIS_NOTE_2026-12-15.md.
The estimator is the released analyze_task43 (C1 crossing, paired bootstrap, A2 rule) without changes.
"""
import argparse
from collections import Counter, defaultdict
import json
import multiprocessing
from pathlib import Path
from statistics import mean

from native.dli.experiments import analyze_task43 as estimator
from pg_delete_analysis import ATTEMPT2, GRIDS, archive_path, job_number, reduce_batch, window_rows
from pg_primary_dispatch import digest, require
from pg_primary_plan import DATA

SCOPE = {'w3-w5': ('w3','w4','w5'), 'a9': ('a9',), 'a14.3': ('a14.3',)}
LLAMA = 'a9-llama-128-ip-W1-20261206-test-hnsw-1'
NATIVE_ONLY = ('agnews-mxbai-1024-euclidean','llama-128-ip')
DECIDABLE = ('supported','not supported','better','worse','equivalent')
NO_METRIC = 'metric not supported by the measured build'


def name(dataset, workload, seed, panel, S, arm):
    return '/'.join(map(str, (dataset, workload, seed, panel, S, arm)))


def series(w):
    return name(w['dataset'], w['workload'], w['seed'], w['panel'], w['S'], w['arm'])


def evaluated(w):
    return range(20) if w['workload'] == 'W3' else range(1,21) if w['study'] == 'a14.3' else range(21)


def inferred(workload):
    return list(range(20)) if workload == 'W3' else list(range(1,21))


def needed(plan, study):
    """Every window of a study. Llama W1 is incomplete for good: its failed gate is never replaced."""
    return [w for w in plan if w['study'] in SCOPE[study] and w['stream'] != LLAMA]


def admit(inputs, plan, study):
    """Pair each window with exactly one run, before any archive is opened."""
    require(inputs['study'] == study and inputs['complete'] is True, 'incomplete or wrong study')
    missing = {(series(w),w['batches'],w['queries']): w for w in needed(plan, study)}
    pairs = defaultdict(list)
    for run in inputs['runs']:
        require(job_number(run['job']) not in ATTEMPT2, 'original failed IVFFlat attempt listed')
        w = missing.pop((series(run),run['batches'],run['queries']), None)
        require(w is not None, 'duplicate or unknown window')
        pairs[series(w)].append((run, w))
    require(not missing, 'missing windows: ' + ', '.join(sorted(w['id'] for w in missing.values())))
    return dict(pairs)


def values(o):
    return dict(W=o['W'], upper=o['upper'], W_index=o['W_index'], L_ns=o['L'], rerank_mean=o['rerank_mean'],
                grid_point=None if o['idx'] is None else o['knobs'][o['idx']])


def load(task):
    """Reduce one series. The raw rows never leave this process."""
    key, pairs, root = task
    w0 = pairs[0][1]
    rows = defaultdict(lambda: defaultdict(dict))
    live, maintenance = {}, {}
    for run, w in pairs:
        for r in window_rows(run, w, root):
            estimator.put(rows, r['batch'], r['budget'], r['query'], r, key)
        low, high = map(int, w['batches'].split(':'))
        archive = archive_path(run, root)
        for line in (archive/w['arm']/'batches.jsonl').read_text().splitlines():
            b = json.loads(line)
            require(live.setdefault(b['batch'], b['live_sha256_u32le']) == b['live_sha256_u32le'], 'replay identity')
            if w['queries'].startswith('0:') and low <= b['batch'] < high:
                require(b['batch'] not in maintenance, 'two owners of one update')
                maintenance[b['batch']] = b['maintenance_seconds']
    batches = list(evaluated(w0))
    require(sorted(rows) == batches == sorted(maintenance), 'incomplete batch coverage')
    obs, fixed = {}, {}
    for b in batches:
        grid = rows.pop(b)
        require(sorted(grid) == GRIDS[w0['arm']] and all(sorted(q) == list(range(1000)) for q in grid.values()),
                'incomplete query coverage')
        if w0['study'] == 'a14.3':
            obs[b] = estimator.observe(grid, 'client_elapsed_ns')
        else:
            obs[b], at50 = reduce_batch(grid)
            if w0['workload'] in ('W4','W5'):
                fixed[b] = at50
    return key, obs, fixed, live, maintenance


def contrasts(study):
    """(family, size, rule, X series, Y series, metric, labels) in the frozen order."""
    out = []
    def add(family, size, rule, cell, X, Y, metrics, SX=1, SY=1):
        dataset, workload, seed, panel = cell
        for metric in metrics:
            out.append((rule, name(*cell,SX,X), name(*cell,SY,Y), metric,
                        dict(family=family, family_size=size, X=X, Y=Y, workload=workload, metric=metric,
                             dataset=dataset, seed=seed, panel=panel, S_X=SX, S_Y=SY, exploratory='ccli' in (X,Y))))
    if study == 'w3-w5':
        cells = [('anchor','W3',s,p) for p in ('mq','ids','ood') for s in (20261201,20261205)]
        for cell in cells + [('anchor',w,20261201,'test') for w in ('W4','W5')]:
            decided = cell[1] == 'W3'
            add('W3-W5-A', 5, 'A' if decided else None, cell, 'dli_best', 'e1', ('work',))
            for Y in ('slmi','ivfflat','hnsw'):
                add('W3-W5-B', 30, 'B' if decided else None, cell, 'dli_best', Y, ('work','latency'))
    elif study == 'a9':
        for cell in [(d,w,20261206,'test') for d in DATA for w in ('W1','W2')]:
            add('A9-A', 14, 'A', cell, 'dli_best', 'e1', ('work',))
            for Y in ('hnsw','slmi4'):
                add('A9-B', 56, 'B', cell, 'dli_best', Y, ('work','latency'))
            for X in ('ccli','cli'):
                for Y in ('dli_best','hnsw','slmi4'):
                    add('A9-C', 70, 'B', cell, X, Y, ('work',))
            add('A9-C', 70, 'B', cell, 'ccli', 'cli', ('work',))
    else:
        cell = ('anchor','W1',20261201,'test')
        for X in ('cli','ccli'):
            for S in (2,4):
                add('D-CLI', 16, 'B', cell, X, X, ('work','latency'), S, 1)
                add('D-CLI', 16, 'B', cell, X, 'hnsw', ('work','latency'), S, S)
    return out


OBS = {}
RESAMPLES = estimator.RESAMPLES


def contrast(item):
    rule, X, Y, metric, labels = item
    estimator.BATCHES = inferred(labels['workload'])
    x, y, size = OBS[X], OBS[Y], labels['family_size']
    r = estimator.compare(x, y, metric, RESAMPLES, size, rule)
    if metric == 'work':
        r['index_only'] = estimator.compare(x, y, 'index', RESAMPLES, size, None)
    return dict(labels, **r)


def replication(rows):
    out = []
    groups = defaultdict(list)
    for r in rows:
        if r['workload'] == 'W3':
            groups[r['dataset'],r['panel'],r['X'],r['Y'],r['metric']].append(r)
    for key, pair in groups.items():
        pair.sort(key=lambda r: r['seed'])
        require([r['seed'] for r in pair] == [20261201,20261205], 'replication seeds')
        decisions = [r['decision'] for r in pair]
        out.append(dict(zip(('dataset','panel','X','Y','metric'), key), decisions=decisions,
                        replicated=decisions[0] == decisions[1] and decisions[0] in DECIDABLE))
    return out


def fixed_work(obs, at50):
    batches = range(1,21)
    attained = [obs[b]['W'] for b in batches if obs[b]['W'] is not None]
    recall = [at50[b]['at_50k'] for b in batches if at50[b]['method'] in ('exact','interpolated')]
    return dict(mean_W=mean(attained) if attained else None, recall_50k=mean(recall) if recall else None,
                methods=dict(Counter(at50[b]['method'] for b in batches)))


def diagnostics(obs, maintenance):
    return dict(unattained_batches=[b for b,o in obs.items() if o['W'] is None],
                nonmonotone_batches=[b for b,o in obs.items()
                                     if any(y < x for x,y in zip(o['work'].mean(axis=1), o['work'].mean(axis=1)[1:]))],
                maintenance_seconds={str(b): s for b,s in sorted(maintenance.items())}, index_bytes=None)


def analyze(study, inputs, plan, root, workers=8):
    pairs = admit(inputs, plan, study)
    per_arm, baseline, diag, fixed, live = {}, {}, {}, {}, {}
    OBS.clear()
    ctx = multiprocessing.get_context('fork')
    with ctx.Pool(workers) as pool:
        for key, obs, at50, hashes, maintenance in pool.imap_unordered(load, [(k,v,root) for k,v in pairs.items()], 1):
            print('loaded', key, flush=True)
            OBS[key] = obs
            stream = key.rsplit('/',3)[0]
            for b, h in hashes.items():
                require(live.setdefault((stream,b), h) == h, 'live set differs between arms')
            diag[key] = diagnostics(obs, maintenance)
            keep = inferred(key.split('/')[1])
            per_arm[key] = {str(b): values(obs[b]) for b in keep}
            if 0 not in keep and 0 in obs:
                baseline[key] = values(obs[0])
            if at50:
                fixed[key] = fixed_work(obs, at50)
    with ctx.Pool(workers) as pool:  # forked after OBS is filled
        rows = []
        for r in pool.imap(contrast, contrasts(study), 1):
            print('compared', len(rows)+1, flush=True)
            rows.append(r)
    unavailable = []
    if study == 'a9':
        unavailable = [dict(dataset=d, workload=w, arm=a, reason=NO_METRIC) for d in NATIVE_ONLY for w in ('W1','W2')
                       for a in ('e1','dli_best','slmi4','cli','ccli')]
        unavailable.append(dict(dataset='llama-128-ip', workload='W1', arm='hnsw',
                                reason='incomplete: window b10-20 failed the mutual tie containment gate'))
    out = dict(study=study, seed=estimator.SEED, resamples=RESAMPLES, per_arm=dict(sorted(per_arm.items())),
               baseline=dict(sorted(baseline.items())), comparisons=rows, excluded_k0={}, unavailable=unavailable,
               diagnostics=dict(sorted(diag.items())))
    if study == 'w3-w5':
        out.update(replication=replication(rows), fixed_work=dict(sorted(fixed.items())))
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument('study', choices=SCOPE)
    for flag in ('--plan','--out-root','--inputs','--output'):
        p.add_argument(flag, type=Path, required=True)
    p.add_argument('--workers', type=int, default=8)
    a = p.parse_args()
    inputs = json.loads(a.inputs.read_text())
    require(inputs['windows_sha256'] == digest(a.plan), 'inputs were built from another window plan')
    out = analyze(a.study, inputs, json.loads(a.plan.read_text()), a.out_root.resolve(), a.workers)
    out['inputs_sha256'] = digest(a.inputs)
    with a.output.open('x') as f:
        json.dump(out, f, indent=1, allow_nan=False)
        f.write('\n')


if __name__ == '__main__':
    main()
