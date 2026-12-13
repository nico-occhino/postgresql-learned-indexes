"""Descriptive W2 paired cleanup costs. No confirmatory decision fields."""
from collections import defaultdict
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pg_secondary_extract import (archive, filtered, inputs, matched_cleanup, pinned,
                                  released, require, summary)

PLAN = '712b93569570169bffeaa1de0bb8c056b1e5f66522c3cfeafbffa7d0a277b05e'
QUERY = '7ea37e3b439f936fb168e7f6bb321b20813557a519af001ce41c3a1b93d0a366'


def performance(grid, arm, n=1000):
    require(set(grid) == released.SENS_GRIDS[arm] and
            all(set(rows) == set(range(n)) for rows in grid.values()), 'grid or query gap')
    require(all(0 <= r['recall30_g1'] <= r['k_eff'] <= 30
                for rows in grid.values() for r in rows.values()), 'hits')
    obs = released.observe(grid, 'elapsed_ns')
    if obs is None:
        return dict(k_eff=0, excluded=True)
    recalls = dict(zip(obs['knobs'], (obs['hits'].mean(axis=1)/obs['k']).tolist()))
    i = obs['idx']
    knob = None if i is None else obs['knobs'][i]
    return dict(k_eff=obs['k'], W=obs['W'], median_ns=obs['L'], upper=obs['upper'],
                attained=i is not None, knob=knob, recall=recalls.get(knob), fixed=recalls)


def extract(root, doc, vacuum):
    costs, points = [], {}
    for run in doc['runs']:
        arm = run['arm']
        if run['workload'] != 'W2' or arm not in ('ivfflat', 'hnsw'):
            continue
        d, table = archive(root, run)
        config = json.loads(pinned(d/'config.json', table['config.json']))
        require(config['plans']['W2']['sha256'] == PLAN and
                config.get('control_vacuum', False) is vacuum and
                config['grids'][arm] == sorted(released.SENS_GRIDS[arm]), 'configuration')
        lo, hi = map(int, run['batches'].split(':'))
        start = 0 if run['queries'] == 'all' else int(run['queries'].split(':')[0])
        runtime = released.checked_jsonl(d, d/'run/W2/runtime.jsonl', table)
        expected = list(range(max(1, lo), hi))
        require([r['batch'] for r in runtime if not r.get('replay_only') and
                 r['arm'] == arm and r['batch'] in expected] == expected, 'runtime gap')
        ledger = defaultdict(list)
        for r in released.checked_jsonl(d, d/'run/W2/batches.jsonl', table):
            require(r['arm'] == arm and r['workload'] == 'W2', 'ledger identity')
            ledger[r['batch']].append(r)
        if start:
            continue
        for panel in run['sets']:
            for b in expected:
                entries = ledger[b]
                times = [r['control_vacuum_s'] for r in entries if 'control_vacuum_s' in r]
                require(entries and len(times) == int(vacuum), 'cleanup ledger')
                row = dict(batch=b, arm=arm, workload='W2', set=panel, query_start=0,
                           replay_only=False, grid=config['grids'][arm], plan_hash=PLAN,
                           query_hash=QUERY, hardware=dict(job=run['job'], cpu='unknown'))
                if vacuum:
                    row['control_vacuum_s'] = times[0]
                costs.append(row)
    for arm, panel in sorted({(r['arm'], r['set']) for r in costs}):
        groups = defaultdict(lambda: defaultdict(dict))
        for r in filtered(root, doc['runs'], 'W2', arm, panel):
            require(r['arm'] == arm, 'arm mismatch')
            released.put(groups, r['batch'], r['budget'], r['query'], r, 'control')
        for b, grid in groups.items():
            points[arm, panel, b] = performance(grid, arm)
    for row in costs:
        row['k_eff'] = points[row['arm'], row['set'], row['batch']]['k_eff']
    return costs, points


def pair(x, y):
    out = dict(original=x, matched=y)
    if x['k_eff']:
        out['fixed_recall_delta'] = {k: y['fixed'][k]-v for k, v in x['fixed'].items()}
        if x['attained'] and y['attained']:
            out['delta'] = {k: y[k]-x[k] for k in ('W', 'median_ns', 'recall')
                            if k != 'W' or not (x['upper'] or y['upper'])}
    return out


def main(root, path, output):
    plan = json.loads(pinned(root/'a10-20261202/plans/W2/plan.json', PLAN))
    require(plan['files']['test.queries.f32'] == QUERY, 'panel hash')
    doc = json.loads(path.read_text())
    require(doc['complete'] and doc['study'] == 'fpg-sens', 'incomplete sensitivity')
    original = inputs(root, 'fpg')
    def reference(data):
        return sorted((r['job'], r['batches'], r['queries'], r['sets'], r['sha256sums_sha256'])
                      for r in data['runs'] if r['workload'] == 'W2' and r['arm'] == 'dli_best')
    require(reference(original) == reference(doc), 'changed DLI reference')
    old, x = extract(root, original, False)
    new, y = extract(root, doc, True)
    cells = matched_cleanup(old, new)
    for cell in cells:
        stats = defaultdict(list)
        for b, row in cell['batches'].items():
            key = cell['arm'], cell['panel'], b
            row.update(pair(x[key], y[key]))
            for label in ('original', 'matched', 'delta'):
                values = row.get(label, {})
                for field in ('W', 'median_ns', 'recall'):
                    if values.get(field) is not None and not (field == 'W' and values.get('upper')):
                        stats[label+'_'+field].append(values[field])
                for knob, value in values.get('fixed', {}).items():
                    stats[f'{label}_fixed_{knob}'].append(value)
            for knob, value in row.get('fixed_recall_delta', {}).items():
                stats[f'delta_fixed_{knob}'].append(value)
        cell['summary'] = {k: summary(v) for k, v in stats.items()}
    with output.open('x') as f:
        json.dump(dict(descriptive=True, cells=cells, plan=PLAN, query=QUERY,
                       limitations='CPU unknown. Replay excluded. No comparable isolated total write time. '
                       'Explicit cleanup rounded to tenths. Independent training limits reference comparisons. '
                       'Work summaries exclude bounds.'), f, allow_nan=False, sort_keys=True)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
