"""Frozen 13 December secondaries. Isolate study, workload, panel and topology."""
from collections import defaultdict
from pathlib import Path
from statistics import mean
import hashlib
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'native/dli/experiments'))
import analyze_task43 as released
from pg_secondary import snapshot, service, harness_proxy, matched_cleanup

PINS = {
 'fpg': ('task43-fpg-inputs-20261210/fpg_inputs.json','6c67d586eab967bd7d68cad077d5bac504b5267411abb1ca2f9ed96e793b9ce8'),
 'mpg': ('task43-analysis-mpg/mpg_inputs.json','510f7f946b2a4e7d5d1cecbd2e61df6b4078c6a1d2537c7708184feb7468e3c5'),
 'dpg': ('task43-analysis-dpg-43837e259613-26415851.pbs-m1.metacentrum.cz/dpg_inputs.json',
         '7eeb42fab0a0f6cc0b16aa82b8a00f7f8212cf7214f36d0511d00b2414d61b09'),
 'dpg-rerun': ('task43-analysis-dpg-rerun-681040246142-26457242.pbs-m1.metacentrum.cz/dpg-rerun_inputs.json',
               '700da7bfb83656d49d14c18677a5593b568f3e1d8d287c5c9ed7bad71f3d955c')}
BATCHES = set(range(1,21))
ARMS = ('e1','dli_best','cli','ccli','hnsw','ivfflat')


def require(ok, label):
    if not ok:
        raise ValueError(label)


def pinned(path, digest):
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest()==digest, str(path))
    return data


def inputs(root, series):
    name, digest = PINS[series]
    doc = json.loads(pinned(root/'a10-20261202'/name,digest))
    require(doc['complete'] and doc['study']==series,series)
    return doc


def archive(root, run):
    d = released.resolve(run['dir'],root)
    require(d.name.endswith(run['job']) and not run['job'].startswith('26399984.'),'unexpected archive')
    pinned(d/'SHA256SUMS',run['sha256sums_sha256'])
    return d,released.sums(d)


def summary(values):
    values = list(values)
    return dict(n=len(values),mean=mean(values),range=[min(values),max(values)]) if values else dict(n=0)


def reduce_cell(rows, arm, source, expected, size=1000):
    grid = released.SENS_GRIDS.get(arm,released.SENS_GRIDS['dli_best'])
    groups = defaultdict(list)
    for r in rows:
        require(r['arm']==arm and r['batch'] in expected,'arm or batch')
        require(0 <= r['recall30_g1'] <= r['k_eff'] <= 30,'invalid hits')
        groups[r['batch']].append(r)
    require(set(groups)==expected,'batch gap')
    snaps = {}
    for b,g in sorted(groups.items()):
        require({r['budget'] for r in g}==grid,'grid mismatch')
        snaps[b] = snapshot(g,source,size)
    targets = [s['target'] for s in snaps.values() if s.get('target')]
    return dict(batches=snaps,service=service(snaps.values()),
                at_50k=summary(s['at_50k'] for s in snaps.values() if s.get('method') in ('exact','interpolated')),
                capped=summary(s['at_50k'] for s in snaps.values() if s.get('method')=='capped'),
                target={f:summary(t[f] for t in targets if t[f] is not None)
                        for f in ('recall','raw_candidates','mean_ns','p50_ns','p95_ns')},
                unattained=[b for b,s in snaps.items() if not s.get('target') and 'excluded' not in s],
                excluded=[b for b,s in snaps.items() if 'excluded' in s])


def filtered(root,runs,w,arm,panel):
    for run in runs:
        if (run['workload'],run['arm'])!=(w,arm) or panel not in run['sets']:
            continue
        d,table = archive(root,run)
        lo,hi = map(int,run['batches'].split(':'))
        start,end = (0,1000) if run['queries']=='all' else map(int,run['queries'].split(':'))
        for r in released.checked_jsonl(d,d/'run'/w/'rows.jsonl',table):
            if lo <= r['batch'] < hi and r['batch'] and r['set']==panel:
                require(r['workload']==w and start<=r['query']<end and r['server_ns']==r['elapsed_ns'], 'F-PG identity')
                yield r


def distributed(root,series,parts,arm,shards,times):
    for run in parts:
        if run['arm']!=arm or run.get('S',1)!=shards:
            continue
        d,table = archive(root,run)
        lo,hi = map(int,run.get('queries','0:1000').split(':'))
        if lo==0:
            for r in released.checked_jsonl(d,d/arm/'batches.jsonl',table):
                require(r['arm']==arm and r['S']==shards,'update identity')
                if r['batch']!=0:
                    times.append(dict(series=series,arm=arm,S=shards,workload='W1',query_start=lo,
                                      replay_only=False,batch=r['batch'],maintenance_seconds=r['maintenance_seconds']))
        for r in released.checked_jsonl(d,d/arm/'rows.jsonl',table):
            require(r['set']=='test' and r['S']==shards and lo<=r['query']<hi,'D-PG partition')
            yield r


def capped(rows, arm, knob, size=1000):
    parts = defaultdict(dict)
    for r in rows:
        p,q = r['pass'],r['query']
        require(r['arm']==arm and r['knob']==knob and r['consistent'] and q not in parts[p],'capped identity')
        parts[p][q] = r
    require(set(parts)=={1,2,3},'pass count')
    result = {}
    for p,qs in parts.items():
        require(set(qs)==set(range(size)),'capped panel')
        ns = sorted(r['client_ns'] for r in qs.values())
        result[p] = dict(recall=mean(r['recall30_g1'] for r in qs.values())/30,
                         p50_ns=ns[size//2], p95_ns=ns[95*size//100],client_qps=1e9/mean(ns))
    return result


def a12(root):
    out = dict(study='A12-PG descriptive', input_sha256={k:v[1] for k,v in PINS.items()},
               concurrent_service='not performed',unknown=['peak RSS','isolated heap and index bytes',
               'dead-entry counters','pure maintenance','pure IPS/DPS','plain source recall'],
               caveats=['F-PG filtered server only, W2 original controls lack batch VACUUM',
                        'D-PG client latency, original confounded, rerun descriptive',
                        'Composite throughput and costs include ANALYZE and verification'])
    fpg = inputs(root,'fpg')
    out['fpg'] = {}
    for w,s in released.CELLS:
        panel = 'test_ind_'+s
        for arm in ARMS:
            key = '/'.join((w,arm,panel))
            print(key,flush=True)
            out['fpg'][key] = reduce_cell(filtered(root,fpg['runs'],w,arm,panel),arm,'fpg',BATCHES)
    for series in ('dpg','dpg-rerun'):
        parts = inputs(root,series)['runs']
        out[series] = {}
        for shards in (1,2,4):
            times, cells = [], {}
            for arm in ('dli_best','hnsw'):
                cells[arm] = reduce_cell(distributed(root,series,parts,arm,shards,times),arm,'dpg',BATCHES)
            cells['proxy'] = harness_proxy(times,{a:c['batches'] for a,c in cells.items()},series,shards)
            out[series][shards] = cells
    mpg = inputs(root,'mpg')
    out['mpg-build'],out['mpg-capped'] = {},{}
    for arm in ARMS:
        times = []
        cell = reduce_cell(distributed(root,'mpg-build',mpg['builds'],arm,1,times),arm,'mpg-build',{20})
        require(sorted(t['batch'] for t in times)==sorted(BATCHES),'build update coverage')
        cell['harness_inserts_per_s'] = 900000/sum(t['maintenance_seconds'] for t in times)
        cell['composite_s'] = {t['batch']:t['maintenance_seconds'] for t in times}
        out['mpg-build'][arm] = cell
    for run in mpg['evals']:
        d,table = archive(root,run)
        rows = released.checked_jsonl(d,d/'eval/rows.jsonl',table)
        key = f"{run['arm']}/{run['f']}"
        require(key not in out['mpg-capped'],'duplicate cap')
        out['mpg-capped'][key] = dict(knob=run['knob'],budget_bytes=run['budget_bytes'],
                                       passes=capped(rows,run['arm'],run['knob']))
    require(len(out['mpg-capped'])==18,'missing cap')
    return out


if __name__ == '__main__':
    data = a12(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('x') as f:
        json.dump(data,f,indent=1,allow_nan=False)
        f.write('\n')
