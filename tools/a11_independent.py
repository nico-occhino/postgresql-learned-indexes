"""Independent A11 latency cross-check from retained test rows."""
import argparse, collections, hashlib, json
from pathlib import Path
import numpy as np

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1<<20),b''): h.update(b)
    return h.hexdigest()

def read_rows(path, expected):
    if expected and sha(path)!=expected: raise ValueError(f'checksum mismatch {path}')
    with path.open() as f:
        for line in f: yield json.loads(line)

def select_and_interpolate(curve):
    """Use the first positive search knob reaching 0.90, then interpolate work.

    Budget zero is the exact-search audit, not a selectable ANN setting.  The
    latency uses the attained grid point; W@0.90 uses the two batch-mean
    recall/work points bracketing the threshold.  A first-point crossing is
    an upper bound and uses that point's work directly.
    """
    points = sorted((b, hits, work) for b, hits, work in curve if b > 0)
    target_hits = 9 * 30 * 1000 // 10
    for i, (budget, hits, work) in enumerate(points):
        if hits * 10 >= 9 * 30 * 1000:
            if i == 0:
                return budget, work
            _, previous_hits, previous_work = points[i - 1]
            if previous_hits * 10 >= 9 * 30 * 1000 or hits == previous_hits:
                return budget, work
            fraction = (target_hits - previous_hits) / (hits - previous_hits)
            return budget, previous_work + fraction * (work - previous_work)
    raise ValueError('0.90 not attained')

def load(manifest, root):
    groups=collections.defaultdict(list)
    for r in manifest['runs']:
        d=Path(r['path'].replace('$ROOT',str(root)))
        hashes={}
        check=d.parent/'SHA256SUMS'
        if check.exists():
            for line in check.read_text().splitlines():
                h,n=line.split(maxsplit=1);hashes[n.removeprefix('./')]=h
        groups[(r['workload'],r['arm'])].append((r,d,hashes))
    out={}; cpu={}
    for key,parts in groups.items():
        coverage=[];cpu[key]=[]
        for r,_,_ in parts:
            span=r.get('queries','all')
            a,b=(int(x) for x in span.split(':')) if span!='all' else (0,1000)
            coverage.extend(range(a,b));cpu[key].append(r['cpu'])
        if sorted(coverage)!=list(range(1000)):raise ValueError(f'query coverage {key}')
        out[key]={}
        for t in range(1,21):
            work=collections.defaultdict(dict);timed=collections.defaultdict(dict)
            for r,d,hashes in parts:
                for kind,target in [('rows.jsonl',work),('timed_rows.jsonl',timed)]:
                    p=d/f'batch_{t:02d}'/kind
                    rel=str(p.relative_to(d.parent))
                    for row in read_rows(p,hashes.get(rel)):
                        if row['set']!='test':continue
                        b=int(row['budget']);q=int(row['query'])
                        if q in target[b]:raise ValueError('duplicate query')
                        target[b][q]=row
            budgets=sorted(work)
            if not budgets or any(sorted(work[b])!=list(range(1000)) or sorted(timed[b])!=list(range(1000)) for b in budgets):raise ValueError(f'incomplete grid {key} {t}')
            curve=[]
            for b in budgets:
                total=sum(int(work[b][q]['recall30_g1']) for q in range(1000))
                mean_work=np.mean([work[b][q]['scored_total'] for q in range(1000)])
                curve.append((b,total,float(mean_work)))
            chosen,estimated_work=select_and_interpolate(curve)
            lat=np.array([timed[chosen][q]['elapsed_ns'] for q in range(1000)],dtype=np.float64)
            out[key][t]={'knob':chosen,'work':estimated_work,'latency':float(np.median(lat)),'latencies':lat}
        print('loaded',key,flush=True)
    return out,cpu

def main():
    p=argparse.ArgumentParser();p.add_argument('manifest');p.add_argument('root');p.add_argument('reference');p.add_argument('output');a=p.parse_args()
    root=Path(a.root);manifest=json.load(open(a.manifest));ref=json.load(open(a.reference));data,cpu=load(manifest,root)
    failures=[];maxrel=0.0;checks=0
    def check(label,x,y):
        nonlocal maxrel,checks
        checks+=1;rel=abs(x-y)/max(abs(x),abs(y),1e-300);maxrel=max(maxrel,rel)
        if rel>1e-9:failures.append({'field':label,'independent':x,'reference':y,'relative':rel})
    for key,rows in data.items():
        name='/'.join(key);arm=ref['arms'][name]
        check(name+'.mean_W',np.mean([rows[t]['work'] for t in rows]),arm['mean_W'])
        check(name+'.mean_latency_ns',np.mean([rows[t]['latency'] for t in rows]),arm['mean_latency_ns'])
    for c in ref['comparisons']:
        name=f"{c['workload']}/{c['X']}/{c['Y']}";x=data[c['workload'],c['X']];y=data[c['workload'],c['Y']]
        ts=sorted(set(x)&set(y)); point=np.mean([x[t]['latency'] for t in ts])/np.mean([y[t]['latency'] for t in ts])
        check(name+'.R',point,c['R'])
        rng=np.random.default_rng(20261204); draws=[]
        for _ in range(10000):
            xx=[];yy=[]
            for t in ts:
                pick=rng.integers(0,1000,1000)
                xx.append(np.median(x[t]['latencies'][pick])); yy.append(np.median(y[t]['latencies'][pick]))
            draws.append(np.mean(xx)/np.mean(yy))
        for label,level in [('ci95',.95),('ci_bonferroni',c['bonferroni_level'])]:
            lo,hi=np.quantile(draws,[(1-level)/2,1-(1-level)/2])
            for i,v in enumerate((lo,hi)):check(name+f'.{label}[{i}]',float(v),c[label][i])
        print('compared',name,flush=True)
    result={'status':'AGREE' if not failures else 'DISAGREE','checks':checks,'max_relative':maxrel,'failures':failures,'cpu_models':{f'{k[0]}/{k[1]}':v for k,v in cpu.items()}}
    with open(a.output,'x') as f:json.dump(result,f,indent=2)
    print(result['status'],checks,maxrel,'failures',len(failures),flush=True)
if __name__=='__main__':main()
