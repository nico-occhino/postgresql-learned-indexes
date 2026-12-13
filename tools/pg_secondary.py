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


def harness_proxy(rows, targets, series, shards):
    """Admitted W1 composite times, kept distinct from pure maintenance."""
    if series not in ('dpg','dpg-rerun') or shards not in (1,2,4):
        raise ValueError('unsupported D-PG series')
    arms = ('dli_best','hnsw')
    payout = {'label': 'descriptive D-PG harness proxy including ANALYZE and verification',
              'series': series, 'S': shards, 'arms': {}, 'break_even_qf': None}
    expected = set(range(1,21))
    costs = {}
    seen = {a:{} for a in arms}
    for r in rows:
        arm = r['arm']
        if (r['series'],r['S'],r['workload']) != (series,shards,'W1') or arm not in arms:
            raise ValueError('mixed timing source')
        if r['replay_only'] or r['query_start'] or r['batch'] == 0:
            continue
        b, t = r['batch'], r['maintenance_seconds']
        if b not in expected or b in seen[arm] or not isfinite(t) or t <= 0:
            raise ValueError('invalid composite batch')
        seen[arm][b] = t
    for arm in arms:
        by_batch = targets[arm]
        if set(seen[arm]) != expected or set(by_batch) != expected:
            payout['arms'][arm] = {'unavailable': 'incomplete stream'}
            continue
        mc = mean(seen[arm].values())
        report = {'harness_inserts_per_s': 45000/mc, 'mean_composite_s': mc}
        payout['arms'][arm] = report
        summary = service(by_batch.values())
        if summary is None:
            report['unavailable'] = 'missing crossing'
            continue
        sc = summary['search_s']
        costs[arm] = sc, mc
        report.update(client_p50_mean_s=sc, harness_ac_s=amortize(sc,mc,45000))
    if len(costs) == 2:
        payout['break_even_qf'] = crossover(costs[arms[0]],costs[arms[1]],45000)
    return payout


def matched_cleanup(original, matched):
    """Pair canonical partitions after checksummed extraction and immutable plan verification."""
    def canonical(records, vacuum):
        result = {}
        for r in records:
            if r['replay_only'] or r['query_start'] or r['batch'] == 0:
                continue
            key = (r['arm'],r['set'],r['batch'])
            if (r['workload'] != 'W2' or r['arm'] not in ('hnsw','ivfflat')
                    or not 1 <= r['batch'] <= 20 or key in result):
                raise ValueError('unexpected or duplicate control')
            if ('control_vacuum_s' in r) != vacuum:
                raise ValueError('wrong cleanup policy')
            t = r.get('control_vacuum_s',0)
            if not isfinite(t) or t < 0:
                raise ValueError('invalid cleanup duration')
            result[key] = r
        return result
    old, new = canonical(original,False), canonical(matched,True)
    result = []
    for arm in ('hnsw','ivfflat'):
        for s in ('1','0.3','0.1','0.03','0.01'):
            panel = 'test_ind_'+s
            paired, missing = {}, []
            for b in range(1,21):
                key = arm,panel,b
                if key not in old or key not in new:
                    missing.append(b)
                    continue
                x,y = old[key],new[key]
                if any(x[k] != y[k] for k in ('plan_hash','query_hash','grid','k_eff')):
                    raise ValueError('incompatible control pair')
                paired[b] = {'original_scheduled_s':0, 'matched_s':y['control_vacuum_s'],
                             'difference_s':y['control_vacuum_s'], 'hardware':[x['hardware'],y['hardware']]}
            values = [p['difference_s'] for p in paired.values()]
            result.append(dict(arm=arm,panel=panel,batches=paired,missing=missing,n=len(values),
                               mean_s=mean(values) if values else None,
                               range_s=[min(values),max(values)] if values else None))
    return result
