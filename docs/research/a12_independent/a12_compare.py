import collections, json, math, sys

ours, peer = (json.load(open(p)) for p in sys.argv[1:3])
key = lambda c: (c['workload'], c['seed'], c['arm'], c['panel'])
a, b = ({key(x): x for x in z['cells']} for z in (ours, peer))
failures, counts = [], collections.Counter()
maxrel = 0.0
def check(k, field, x, y, numeric=False):
    global maxrel
    counts['checked'] += 1
    if numeric and x is not None and y is not None:
        rel = abs(x-y)/max(abs(x),abs(y),1e-300)
        maxrel = max(maxrel, rel)
        same = math.isfinite(rel) and rel <= 1e-9
    else:
        rel, same = None, x == y
    if not same:
        failures.append({'key': k, 'field': field, 'independent': x, 'reference': y, 'relative_difference': rel})

check('all', 'cell_keys', sorted(a), sorted(b))
for k in sorted(a.keys() & b.keys()):
    x,y=a[k],b[k]; r=y['recall_at_50k']; w=y['at_w090']
    for f,u,v in [('recall_at_50k.mean',x['at50_mean'],r['mean']),('recall_at_50k.min',x['at50_range'][0],r['min']),('recall_at_50k.max',x['at50_range'][1],r['max']),('g1',x['g1_mean'],w['recall_g1']),('source',x['source_mean'],w['recall_source_gold']),('SC',x['SC'],y['SC_seconds']),('MC',x['MC'],y['MC_seconds_per_batch'])]:
        check(k,f,u,v,True)
    check(k,'batches_attained',x['n_crossing'],w['batches_attained'])
    check(k,'SC_batches',x['n_crossing'],y['SC_batches'])
    check(k,'kinds',dict(collections.Counter(z['at50']['kind'] for z in x['records'])),r['kinds'])
    for q in sorted(x['AC'],key=float):
        yy={float(z):v for z,v in y['AC_seconds'].items()}
        check(k,'AC.'+q,x['AC'][q],yy.get(float(q)),True)
    for field in ('QPS_single_thread','IPS','DPS'):
        check(k,'translation.'+field,x['translation'][field],y['translation'][field],True)
    check(k,'translation.deletes_per_batch',x['translation']['deletes_per_batch'],y['translation']['deletes_per_batch'])

aa={(tuple(z['key']),z['other']):z for z in ours['comparisons'] if z['kind'] != 'unavailable'}
bb={((z['workload'],z['seed'],z['panel']),z['Y']):z for z in peer['break_even']}
check('all','break_even_keys',sorted(aa),sorted(bb))
for k in sorted(aa.keys() & bb.keys()):
    x,y=aa[k],bb[k]
    check(k,'QF_star',x['qf_star'],y['QF_star'],True)
    normal={'DLI-best cheaper above QF*':'cheaper above','DLI-best cheaper below QF*':'cheaper below'}
    check(k,'reading',x['kind'],normal.get(y['reading'],y['reading']))
out={'cells_independent':len(a),'cells_reference':len(b),'break_even_independent':len(aa),'break_even_reference':len(bb),'checks':counts['checked'],'max_relative_difference':maxrel,'mismatch_count':len(failures),'mismatches':failures}
with open(sys.argv[3],'w') as f: json.dump(out,f,indent=2,allow_nan=False)
print(json.dumps(out,indent=2,allow_nan=False))
