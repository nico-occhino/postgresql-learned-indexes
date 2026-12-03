"""Manifest-driven independent A10 analysis; test panels require explicit authorization."""
import argparse, json
from collections import defaultdict
from pathlib import Path
import numpy as np
from a10_independent_smoke import POLICY, FAMILY, sha, transition, crossing, compare

def load_chunk(item,panel):
    root=Path(item['archive']).resolve(); plan_path=Path(item['plan']).resolve()
    run_rel=Path(item.get('run','run'))
    if run_rel.is_absolute() or '..' in run_rel.parts: raise ValueError('invalid run path')
    sums=root/'SHA256SUMS'
    if sha(sums)!=item['manifest_sha256'] or sha(plan_path)!=item['plan_sha256']:
        raise ValueError('archive manifest or plan hash mismatch')
    manifest={line.split(maxsplit=1)[1].removeprefix('./'):line.split(maxsplit=1)[0] for line in sums.read_text().splitlines()}
    plan=json.loads(plan_path.read_text()); workload=item['workload']; arm=item['arm']
    observed={}; gates=[]
    for batch in item['batches']:
        paths=[root/run_rel/f'batch_{batch:02d}'/name for name in ('rows.jsonl','timed_rows.jsonl')]
        for path in paths:
            name=path.relative_to(root).as_posix()
            if name not in manifest or sha(path)!=manifest[name]: raise ValueError('row checksum mismatch: '+name)
        groups=defaultdict(dict); timed=defaultdict(dict)
        for path,target in zip(paths,(groups,timed)):
            with path.open() as stream:
                for line in stream:
                    row=json.loads(line); name=row['set']
                    if name not in item['sets'] or row['policy']!=POLICY[arm]: continue
                    if not (name==panel or name.startswith((panel+'_ind_',panel+'_cor_'))): raise ValueError('wrong panel')
                    key=(name,int(row['budget'])); q=int(row['query'])
                    if q in target[key]: raise ValueError('duplicate query')
                    target[key][q]=row if target is groups else row['elapsed_ns']
        if {k[0] for k in groups}!=set(item['sets']): raise ValueError('missing declared set')
        for name in item['sets']:
            budgets=sorted(k[1] for k in groups if k[0]==name); maps=[groups[name,k] for k in budgets]
            ids=sorted(maps[0]); n=plan['batches'][batch]['sets'][name]['n']
            if ids!=list(range(n)) or any(sorted(m)!=ids for m in maps): raise ValueError('incomplete query grid')
            for m in maps:
                for q in ids:
                    row=m[q]; k=row['k_eff']; hit=row['recall30_g1']; work=row['scored_total']
                    if not isinstance(k,int) or not 0<=k<=30 or not isinstance(hit,int) or not 0<=hit<=k or not isinstance(work,int) or work<0:
                        raise ValueError('invalid filtered-recall or work count')
            filtered=name not in (panel,panel+'_ind_1')
            transitions=set()
            for i in range(len(budgets)-1):
                a,b=maps[i:i+2]
                if sum(b[q]['scored_total'] for q in ids)>=sum(a[q]['scored_total'] for q in ids): continue
                good,reasons=transition(arm,a,b,(budgets[i],budgets[i+1],budgets[-1]),filtered)
                gates.append({'batch':batch,'set':name,'from':budgets[i],'to':budgets[i+1], 'accepted':good,'reasons':dict(reasons)})
                if good and filtered: transitions.add((budgets[i],budgets[i+1]))
            if any(any(m[q]['k_eff']!=maps[0][q]['k_eff'] for m in maps) for q in ids): raise ValueError('k_eff varies by knob')
            if len({maps[0][q]['k_eff'] for q in ids})>1: raise ValueError('k_eff varies within set')
            keep=[q for q in ids if maps[0][q]['k_eff']>0]
            if not keep: observed[name,batch]=None; continue
            recall=np.array([[m[q]['recall30_g1']/m[q]['k_eff'] for q in keep] for m in maps])
            work=np.array([[m[q]['scored_total'] for q in keep] for m in maps])
            W,idx,upper=crossing(recall.mean(axis=1),work.mean(axis=1)); latency=None
            if idx is not None:
                t=timed[name,budgets[idx]]
                if any(q not in t for q in keep): raise ValueError('missing timed queries')
                latency=np.array([t[q] for q in keep],dtype=float)
            observed[name,batch]={'ids':keep,'k_eff':maps[0][keep[0]]['k_eff'],'recall':recall,'work':work,'budgets':budgets,'W':W,'idx':idx,'upper':upper,'latency':latency,'bracket_transition':idx is not None and idx>0 and (budgets[idx-1],budgets[idx]) in transitions}
    return observed,gates

def run(manifest,panel):
    if panel=='test' and set(manifest['analysis_batches'])!=set(range(1,21)):
        raise ValueError('A10 test estimand requires batches 1–20')
    grouped=defaultdict(dict); gates=defaultdict(list); plan_hashes=defaultdict(set)
    for item in manifest['chunks']:
        w,arm=item['workload'],item['arm']
        if w not in ('W1','W2') or arm not in POLICY: raise ValueError('unknown workload or arm')
        plan_hashes[w].add(item['plan_sha256'])
        observations,points=load_chunk(item,panel)
        for key,value in observations.items():
            if key in grouped[w,arm]: raise ValueError('overlapping chunks')
            grouped[w,arm][key]=value
        gates[w,arm].extend(points)
    if any(len(x)!=1 for x in plan_hashes.values()): raise ValueError('arms do not share a pinned plan')
    out=[]; missing=[]
    for w in ('W1','W2'):
        for family,base in [('F-A','E1'),('F-B','HNSW'),('F-B','S-LMI4')]:
            x,y=grouped[w,'DLI-best'],grouped[w,base]
            if not x or not y: missing.append([w,family,base]); continue
            names=[panel+'_ind_'+s for s in ('1','0.3','0.1','0.03','0.01')]
            if w=='W1': names += [panel+'_ind_0.003',panel+'_cor_0.1',panel+'_cor_0.01']
            for name in names:
                a={k:v for k,v in x.items() if k[0]==name and k[1] in manifest['analysis_batches']}
                b={k:v for k,v in y.items() if k[0]==name and k[1] in manifest['analysis_batches']}
                if set(a)!=set(b) or {k[1] for k in a}!=set(manifest['analysis_batches']):
                    missing.append([w,family,base,name]); continue
                for metric in (('work',) if family=='F-A' else ('work','latency')):
                    result=compare(a,b,family,metric); exploratory=name.startswith(panel+'_cor_')
                    failed=any(not point['accepted'] for point in gates[w,'DLI-best']+gates[w,base])
                    if failed:
                        result['decision']=None; result['decision_before_bound_rule']=None; result['label']='failed work gate'
                    elif exploratory:
                        result['decision']=None; result['decision_before_bound_rule']=None; result['label']='descriptive (correlated filter)'
                    out.append({'workload':w,'set':name,'family':family,'baseline':base,'metric':metric,'exploratory':exploratory,**result})
    points=[{'workload':w,'arm':arm,'set':name,'batch':batch,'W':point['W'] if point else None,'upper_bound':point['upper'] if point else False} for (w,arm),groups in grouped.items() for (name,batch),point in groups.items()]
    primary_a=[c for c in out if c['family']=='F-A' and not c['exploratory']]
    return {'scope':panel,'seed':20261204,'resamples':10000,'family_sizes':FAMILY,'family_a_summary':{'cells_scheduled':11,'cells_run':len(primary_a),'supported':sum(c['decision']=='supported' for c in primary_a)},'gates':{f'{w}/{a}':{'pass':all(x['accepted'] for x in v),'transitions':v} for (w,a),v in gates.items()},'points':points,'comparisons':out,'missing':missing}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('manifest',type=Path); p.add_argument('output',type=Path); p.add_argument('--panel',choices=('val','test'),default='val'); p.add_argument('--author-authorized-test',action='store_true'); a=p.parse_args()
    if a.panel=='test' and not a.author_authorized_test: p.error('test-panel access requires author authorization')
    manifest=json.loads(a.manifest.read_text())
    forbidden=any('/a10-20261202/results/' in str(Path(item[key]).resolve()) for item in manifest['chunks'] for key in ('archive','plan'))
    if forbidden and not a.author_authorized_test: p.error('A10 primary archives require author authorization')
    result=run(manifest,a.panel)
    result['input_manifest_sha256']=sha(a.manifest)
    with a.output.open('x') as out: json.dump(result,out,indent=2,allow_nan=False); out.write('\n')
    print(json.dumps({'gates':{k:v['pass'] for k,v in result['gates'].items()},'cells':len(result['comparisons']),'missing':result['missing']}))

if __name__=='__main__': main()
