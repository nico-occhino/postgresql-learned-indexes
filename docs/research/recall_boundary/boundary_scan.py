"""Read frozen run manifests and detect exact 0.90 recall boundaries.

No input or estimator is modified. An exact tie uses integer arithmetic;
float columns reproduce NumPy's query-major axis-0 reduction. Filtered
panels use their per-query k_eff and are evaluated only for constant k.
"""
import argparse, collections, json, os, sys
from pathlib import Path
import numpy as np

ROOT = Path(os.environ['A12_ROOT'])
POLICY = {'DLI-best':'proportional_native','E1':'mdn_code','HNSW':'hnsw_ef',
          'IVF':'static_nprobe','S-LMI':'static_nprobe','S-LMI4':'static_nprobe'}

def path(s):
    p = Path(s.replace('$ROOT', str(ROOT))).resolve()
    if not p.is_relative_to(ROOT.resolve()): raise ValueError('input outside root')
    return p

def candidates(study, run):
    if study == 'A12':
        d=path(run['dir']); return [(p, int(p.parent.name[-2:])) for p in sorted(d.glob('batch_*/rows.jsonl'))]
    if study == 'A10':
        d=path(run['path']); return [(p, int(p.parent.name[-2:])) for p in sorted(d.glob('batch_*/rows.jsonl'))]
    d=path(run.get('path',run.get('dir')))
    if (d/'rows.jsonl').is_file(): return [(d/'rows.jsonl',None)]
    if (d/'run/rows.jsonl').is_file(): return [(d/'run/rows.jsonl',None)]
    if d.name == 'run':
        return [(p,int(p.parent.name[-2:])) for p in sorted(d.glob('batch_*/rows.jsonl'))]
    return [(p,int(p.parent.name[-2:])) for p in sorted((d/'run').glob('batch_*/rows.jsonl'))]

def scan(study,run):
    files=candidates(study,run)
    if not files: raise ValueError('no rows for '+repr(run))
    groups=collections.defaultdict(dict)
    allowed=set(run.get('sets',[]))
    batch_allow=set(run.get('analysis_batches',[]))
    arm=run.get('arm','')
    for file,batch in files:
        with file.open() as f:
            for line in f:
                row=json.loads(line); b=int(row.get('batch',batch)); panel=row.get('set','')
                if not (panel.startswith('test') or
                        (run.get('workload') == 'W3' and panel in ('mq','ids','ood'))):
                    continue
                if allowed and panel not in allowed: continue
                if run.get('panel') and panel != run['panel']: continue
                if batch_allow and b not in batch_allow: continue
                if study in ('A12','A8','A10') and b == 0 and run.get('workload') != 'W3': continue
                pol=row.get('policy')
                if arm in POLICY and pol is not None and pol != POLICY[arm]: continue
                k=int(row.get('k_eff',30)); q=int(row['query']); budget=int(row['budget'])
                if k<=0: continue
                slot=groups[(b,panel,pol)].setdefault(budget,{})
                if q in slot: raise ValueError('duplicate query')
                slot[q]=(int(row['recall30_g1']),k)
    hits=[]
    for (batch,panel,pol),grid in sorted(groups.items(),key=lambda x:str(x[0])):
        budgets=sorted(grid); ids=sorted(grid[budgets[0]])
        if not ids or any(sorted(grid[b])!=ids for b in budgets): raise ValueError('unequal query sets')
        if len({grid[b][q][1] for b in budgets for q in ids})!=1: raise ValueError('varying k_eff')
        k=grid[budgets[0]][ids[0]][1]
        arr=np.array([[grid[b][q][0] for b in budgets] for q in ids],dtype=float)/k
        fm=arr.mean(axis=0)
        totals=[sum(grid[b][q][0] for q in ids) for b in budgets]
        exact=[10*t >= 9*k*len(ids) for t in totals]
        # NumPy scalar booleans are not JSON serializable, even though their
        # printed representation looks like an ordinary Python bool.
        float_yes=[bool(x >= .9) for x in fm]
        first_exact=next((b for b,v in zip(budgets,exact) if v),None)
        first_float=next((b for b,v in zip(budgets,float_yes) if v),None)
        for i,b in enumerate(budgets):
            if 10*totals[i]==9*k*len(ids):
                hits.append({'batch':batch,'panel':panel,'policy':pol,'budget':b,'n':len(ids),'k_eff':k,
                             'hits':totals[i],'float_mean':float(fm[i]),'float_pass':float_yes[i],
                             'first_exact':first_exact,'first_float':first_float,'selection_flips':first_exact!=first_float})
    return hits,len(groups)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('manifests');ap.add_argument('out');args=ap.parse_args()
    manifest=json.load(open(args.manifests)); out={'runs':[],'errors':[]}
    for study, entries in manifest.items():
        for i,run in enumerate(entries):
            identity={k:run[k] for k in ('dataset','workload','seed','arm','job','panel','plan_variant') if k in run}
            identity['study']=study; identity['path']=run.get('dir',run.get('path'))
            try:
                found,groups=scan(study,run)
                out['runs'].append({'identity':identity,'groups':groups,'exact_boundary_cells':found})
            except Exception as exc:
                out['errors'].append({'identity':identity,'error':str(exc)})
            print(study,i+1,'/',len(entries),'errors',len(out['errors']),flush=True)
    with open(args.out,'x') as f:json.dump(out,f,indent=2,allow_nan=False)
if __name__=='__main__':main()
