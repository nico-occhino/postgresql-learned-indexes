"""Part A: AG News (Euclidean) and Llama (inner product). Rules: docs/research/task43/metrics/ANALYSIS_A_2026-12-17.md.

inputs OUT ROOT WINDOWS.json INPUTS.json              lists the verified windows from the ledger
analyze OUT WINDOWS.json INPUTS.json RESULT.json      one run, complete inputs only

The estimator, row checks and decision rules are those of pg_primary_analysis.py, without change.
"""
import argparse
from collections import defaultdict
import json
import multiprocessing
from pathlib import Path
import re

import pg_primary_analysis as primary
from pg_delete_analysis import GRIDS, normalize
from pg_primary_dispatch import digest, require, verify

BUILD = '26570664'
METRIC = {'agnews-mxbai-1024-euclidean': 'euclid', 'llama-128-ip': 'dot'}
DIMENSION = {'agnews-mxbai-1024-euclidean': 1024, 'llama-128-ip': 128}
ARMS = ('e1', 'dli_best', 'slmi4', 'hnsw')


def windows(plan):
    """The frozen windows in the form that the primary analyzer reads."""
    rows = [dict(w, study='a9', S=1, stream=w['id'].rsplit('-b', 1)[0], request=w['study']) for w in plan if w['study'] == 'a9m']
    require({(w['dataset'], w['workload'], w['arm']) for w in rows} ==
            {(d, x, a) for d in METRIC for x in ('W1', 'W2') for a in ARMS}, 'window plan')
    return rows


def window_rows(run, w, root):
    """As pg_delete_analysis.window_rows, for the archives and build of the metric follow-up."""
    archive = Path(run['dir'].replace('$OUT', str(root)))
    require(archive.name == f"pg-metrics-{w['id']}-{run['job']}.pbs-m1.metacentrum.cz" and run['build'] == BUILD
            and run['grid'] == GRIDS[w['arm']] and run['metric'] == METRIC[w['dataset']]
            and all(run[k] == w[k] for k in ('dataset', 'workload', 'arm', 'seed', 'panel', 'S', 'batches', 'queries')),
            'window identity mismatch')
    require(digest(archive/'SHA256SUMS') == run['sha256sums_sha256'] == verify(archive, w), 'archive pin')
    cfg = json.loads((archive/f"config-{w['arm']}.json").read_text())
    require(cfg['grid'] == GRIDS[w['arm']] and cfg['metric'] == METRIC[w['dataset']] and not cfg.get('page_reuse'), 'config')
    with (archive/w['arm']/'rows.jsonl').open() as f:
        for r in map(json.loads, f):
            require(r['batch'] in cfg['eval_batches'] and r['budget'] in cfg['grid']
                    and cfg['query_start'] <= r['query'] < cfg['query_end'], 'out-of-window row')
            yield normalize(r, w['arm'], {}, 1, w['panel'])


def contrasts():
    """A9-A and A9-B on the four new cells, with the frozen family sizes of 14 and 56."""
    out = []
    for dataset in METRIC:
        for workload in ('W1', 'W2'):
            cell = (dataset, workload, 20261206, 'test')
            for Y, family, size, rule, metrics in (('e1', 'A9-A', 14, 'A', ('work',)),
                                                   ('hnsw', 'A9-B', 56, 'B', ('work', 'latency')),
                                                   ('slmi4', 'A9-B', 56, 'B', ('work', 'latency'))):
                for m in metrics:
                    out.append((rule, primary.name(*cell, 1, 'dli_best'), primary.name(*cell, 1, Y), m,
                                dict(family=family, family_size=size, X='dli_best', Y=Y, workload=workload, metric=m,
                                     dataset=dataset, seed=20261206, panel='test', S_X=1, S_Y=1, exploratory=False)))
    return out


def analyze(inputs, plan, root, workers=8):
    require(inputs['study'] == 'a9-metrics' and inputs['complete'] is True, 'incomplete or wrong study')
    missing = {w['id']: w for w in windows(plan)}
    pairs = defaultdict(list)
    for run in inputs['runs']:
        w = missing.pop(run['window'], None)
        require(w is not None, 'duplicate or unknown window')
        pairs[primary.series(w)].append((run, w))
    require(not missing, 'missing windows')
    primary.window_rows = window_rows  # the loader then reads this archive layout
    primary.archive_path = lambda run, root: Path(run['dir'].replace('$OUT', str(root)))
    per_arm, baseline, diagnostics, live = {}, {}, {}, {}
    primary.OBS.clear()
    ctx = multiprocessing.get_context('fork')
    with ctx.Pool(workers) as pool:
        for key, obs, _, hashes, maintenance in pool.imap_unordered(primary.load, [(k, v, root) for k, v in pairs.items()], 1):
            primary.OBS[key] = obs
            for b, h in hashes.items():
                require(live.setdefault((key.rsplit('/', 1)[0], b), h) == h, 'live set differs between arms')
            per_arm[key] = {str(b): primary.values(obs[b]) for b in range(1, 21)}
            baseline[key] = primary.values(obs[0])
            diagnostics[key] = primary.diagnostics(obs, maintenance)
    with ctx.Pool(workers) as pool:  # forked after OBS is filled
        comparisons = list(pool.imap(primary.contrast, contrasts(), 1))
    return dict(study='a9-metrics', seed=primary.estimator.SEED, resamples=primary.RESAMPLES,
                per_arm=dict(sorted(per_arm.items())), baseline=dict(sorted(baseline.items())), comparisons=comparisons,
                diagnostics=dict(sorted(diagnostics.items())))


def make_inputs(out, root, plan, plan_sha):
    last, rejected = {}, []
    for e in map(json.loads, (out/'ledger.jsonl').read_text().splitlines()):
        last[e['id']] = e
        if e['status'] in ('failed', 'cut') and e['id'].startswith('a9m-'):
            rejected.append(dict(window=e['id'], job=e['job'].split('.')[0], reason=e['detail']))
    runs = []
    for w in windows(plan):
        e = last[w['id']]
        require(e['status'] == 'passed', 'not verified: ' + w['id'])
        d = out/f"pg-metrics-{w['id']}-{e['job']}"
        require(digest(d/'SHA256SUMS') == e['detail'], 'ledger hash')
        sums = {l.split(maxsplit=1)[1].removeprefix('./'): l.split()[0] for l in (d/'SHA256SUMS').read_text().splitlines()}
        p = json.loads((root/'a9-20261130/plans'/f"{w['dataset']}-{w['workload']}"/'plan.json').read_text())
        low, high = map(int, w['batches'].split(':'))
        runs.append(dict({k: w[k] for k in ('dataset', 'workload', 'arm', 'seed', 'panel', 'S', 'batches', 'queries')},
                         window=w['id'], job=e['job'].split('.')[0], attempt=e['attempt'], dir='$OUT/'+d.name, build=BUILD,
                         sha256sums_sha256=e['detail'], metric=METRIC[w['dataset']], dimension=DIMENSION[w['dataset']],
                         grid=GRIDS[w['arm']], plan_sha256=digest(root/'a9-20261130/plans'/f"{w['dataset']}-{w['workload']}"/'plan.json'),
                         queries_sha256=[p['files'][p['batches'][b]['sets']['test']['queries']] for b in range(low, high)],
                         gold_sha256=sums[w['arm']+'/oracle.jsonl'], host=e['host'],
                         cluster=re.match('[a-z]+', e['host'])[0] if e['host'] else None,
                         cpu=(d/'cpu.txt').read_text().split(':', 1)[1].strip()))
    return dict(study='a9-metrics', complete=True, windows_sha256=plan_sha, not_admitted=rejected, runs=runs)


def write(path, data):
    with path.open('x') as f:
        json.dump(data, f, indent=1, allow_nan=False)
        f.write('\n')
    print(digest(path), path.name)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='action', required=True)
    for action, names in (('inputs', ('out', 'root', 'plan', 'target')), ('analyze', ('out', 'plan', 'inputs', 'target'))):
        s = sub.add_parser(action)
        for n in names:
            s.add_argument(n, type=Path)
    a = p.parse_args()
    plan = json.loads(a.plan.read_text())
    if a.action == 'inputs':
        write(a.target, make_inputs(a.out, a.root, plan, digest(a.plan)))
        return
    inputs = json.loads(a.inputs.read_text())
    require(inputs['windows_sha256'] == digest(a.plan), 'inputs were built from another window plan')
    write(a.target, dict(analyze(inputs, plan, a.out.resolve()), inputs_sha256=digest(a.inputs)))


if __name__ == '__main__':
    main()
