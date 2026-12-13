"""A12-PG pure reductions on admitted rows. No production extraction before freeze."""
from statistics import mean
from math import isfinite

QF = (.001, .01, .1, 1, 10, 100, 1000)


def snapshot(rows, source, panel_size=1000):
    field = {'fpg': 'elapsed_ns', 'dpg': 'client_elapsed_ns', 'mpg-build': 'client_elapsed_ns'}[source]
    grid = {}
    identity = None
    for row in rows:
        key = tuple(row.get(k) for k in ('workload','arm','S','batch','set','k_eff'))
        if identity is not None and key != identity:
            raise ValueError('mixed batch')
        identity = key
        queries = grid.setdefault(row['budget'], {})
        if row['query'] in queries:
            raise ValueError('duplicate query')
        queries[row['query']] = row
    if not grid or any(set(q) != set(range(panel_size)) for q in grid.values()):
        raise ValueError('incomplete panel')
    k = identity[-1]
    if k == 0:
        return {'excluded': 'k=0'}
    curve, target = [], None
    for knob, queries in sorted(grid.items()):
        group = list(queries.values())
        hits = sum(r['recall30_g1'] for r in group)
        work = mean(r['scored_total'] for r in group)
        recall = hits / (panel_size * k)
        curve.append((work, recall))
        if target is None and 10 * hits >= 9 * panel_size * k:
            ns = sorted(r[field] for r in group)
            target = dict(knob=knob, recall=recall, p50_ns=ns[panel_size//2],
                          p95_ns=ns[95*panel_size//100], mean_ns=mean(ns),
                          raw_candidates=mean(r['raw_candidates'] for r in group)
                          if all('raw_candidates' in r for r in group) else None)
    if all(w > 50000 for w, _ in curve):
        flag, value = 'unreachable', None
    elif all(w < 50000 for w, _ in curve):
        flag, value = 'capped', curve[-1][1]
    else:
        for i, (w, r) in enumerate(curve):
            if w == 50000:
                flag, value = 'exact', r
                break
            if i:
                x, y = curve[i-1]
                if min(x,w) < 50000 < max(x,w):
                    flag, value = 'interpolated', y + (r-y)*(50000-x)/(w-x)
                    break
    return dict(at_50k=value, method=flag, target=target, k=k)


def service(snapshots):
    if not snapshots or any(not r.get('target') for r in snapshots):
        return None
    return dict(qps=1e9/mean(r['target']['mean_ns'] for r in snapshots),
                search_s=mean(r['target']['p50_ns'] for r in snapshots)/1e9)


def maintenance(records, batches):
    """Choose one canonical evaluation partition. Require an audited timing boundary."""
    by_batch = {}
    for r in records:
        if r['replay_only'] or r['query_start'] or r['batch'] not in batches:
            continue
        if r['batch'] in by_batch:
            raise ValueError('duplicate maintenance')
        if r['boundary'] != 'writes_plus_maintenance':
            raise ValueError('incompatible timing boundary')
        by_batch[r['batch']] = r
    if set(by_batch) != set(batches):
        return None
    return mean(r['seconds'] for r in by_batch.values())


def amortize(search, maintenance_s, inserts):
    if inserts <= 0 or not all(isfinite(x) and x >= 0 for x in (search,maintenance_s,inserts)):
        raise ValueError('invalid cost inputs')
    return [(f, search + maintenance_s / (f * inserts)) for f in QF]


def crossover(x, y, inserts):
    ds, dm = x[0]-y[0], x[1]-y[1]
    if ds == dm == 0:
        return 'equal'
    if ds * dm < 0:
        return -dm / (ds * inserts)
    return 'X cheaper' if ds < 0 or dm < 0 else 'Y cheaper'
