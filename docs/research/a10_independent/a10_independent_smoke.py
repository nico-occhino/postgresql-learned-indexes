"""Independent A10 smoke analysis; never reads A10 primary result paths."""
import argparse, hashlib, json
from collections import defaultdict
from pathlib import Path
import numpy as np

ARMS=('E1','DLI-best','HNSW','S-LMI4')
POLICY={'E1':'mdn_code','DLI-best':'proportional_native','HNSW':'hnsw_ef','S-LMI4':'static_nprobe'}
FAMILY={'F-A':11,'F-B':44}

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()

def checked(root,path,manifest):
    rel=path.relative_to(root).as_posix()
    if rel not in manifest or sha(path)!=manifest[rel]: raise ValueError(f'checksum failure: {rel}')

def crossing(recalls,work):
    if recalls[0]>=.9: return float(work[0]),0,True
    for i in range(1,len(recalls)):
        if recalls[i]>=.9:
            t=(.9-recalls[i-1])/(recalls[i]-recalls[i-1])
            return float(work[i-1]+t*(work[i]-work[i-1])),i,False
    return None,None,False

def transition(arm,left,right,knobs,filtered):
    drops=[q for q in left if right[q]['scored_total']<left[q]['scored_total']]
    if not drops: return True,[]
    if not filtered:
        return (arm=='S-LMI4' and knobs[1]==min(knobs[0]*2,knobs[2]) and all(left[q]['scored_total']-right[q]['scored_total']<30 for q in drops)), [('widening_restart',len(drops))]
    def signs(r):
        if arm=='S-LMI4': return float(r['filtered_exact_plans']),int(r['widened'])
        if arm in ('E1','DLI-best'):
            v=r['filtered_route']; return v['exact_members']/(v['widenings']+1),int(v['widenings'])
        return 0.,0
    counts=defaultdict(int); bad=[]
    for q in drops:
        old,widen=signs(left[q]); new,_=signs(right[q])
        switch=new>old
        if switch: counts['plan_switch']+=1
        if widen>0: counts['widening_restart']+=1
        if not (switch or widen>0): bad.append(q)
    return not bad, sorted(counts.items())

def load_run(root,run,workload,arm,manifest):
    plan=root/('plan-'+workload)/'plan.json'; checked(root,plan,manifest)
    plan_data=json.loads(plan.read_text())
    if len(plan_data['batches'])<5: raise ValueError('incomplete smoke plan')
    result={}; gate={'pass':True,'filtered_transition_points':[],'widening_restart_points':[],'non_monotone_points':[]}
    for batch in range(5):
        p=run/f'batch_{batch:02d}'/'rows.jsonl'; checked(root,p,manifest)
        tp=run/f'batch_{batch:02d}'/'timed_rows.jsonl'; checked(root,tp,manifest)
        groups=defaultdict(dict)
        for line in p.open():
            row=json.loads(line); name=row['set']
            if not (name=='val' or name.startswith(('val_ind_','val_cor_'))) or row['policy']!=POLICY[arm]: continue
            key=(name,int(row['budget'])); q=int(row['query'])
            if q in groups[key]: raise ValueError('duplicate query')
            groups[key][q]=row
        timed=defaultdict(dict)
        for line in tp.open():
            row=json.loads(line); name=row['set']
            if not (name=='val' or name.startswith(('val_ind_','val_cor_'))) or row['policy']!=POLICY[arm]: continue
            key=(name,int(row['budget'])); q=int(row['query'])
            if q in timed[key]: raise ValueError('duplicate timed query')
            timed[key][q]=row['elapsed_ns']
        expected_names={name for name in plan_data['batches'][batch]['sets'] if name=='val' or name.startswith('val_ind_') or (workload=='W1' and name.startswith('val_cor_'))}
        observed_names={k[0] for k in groups}
        if observed_names!=expected_names: raise ValueError('missing or unexpected validation filter sets')
        for name in sorted(observed_names):
            budgets=sorted(k[1] for k in groups if k[0]==name)
            maps=[groups[name,k] for k in budgets]; ids=sorted(maps[0])
            if ids!=list(range(plan_data['batches'][batch]['sets'][name]['n'])): raise ValueError('incomplete query cohort')
            if any(sorted(m)!=ids for m in maps): raise ValueError('unpaired query sets')
            for i in range(len(budgets)-1):
                a,b=maps[i:i+2]
                if sum(b[q]['scored_total'] for q in ids)>=sum(a[q]['scored_total'] for q in ids): continue
                filtered=name not in ('val','val_ind_1')
                allowed,why=transition(arm,a,b,(budgets[i],budgets[i+1],budgets[-1]),filtered)
                point={'batch':batch,'set':name,'from':budgets[i],'to':budgets[i+1],'reasons':dict(why)}
                key=('filtered_transition_points' if filtered else 'widening_restart_points') if allowed else 'non_monotone_points'
                gate[key].append(point)
                if not allowed: gate['pass']=False
            keep=[q for q in ids if maps[0][q]['k_eff']>0]
            if len({maps[0][q]['k_eff'] for q in ids})>1: raise ValueError('k_eff differs within a snapshot and filter')
            if any(any(m[q]['k_eff']!=maps[0][q]['k_eff'] for m in maps) for q in ids): raise ValueError('k_eff varies by knob')
            if not keep: result[name,batch]=None; continue
            recall=np.array([[m[q]['recall30_g1']/m[q]['k_eff'] for q in keep] for m in maps],dtype=float)
            work=np.array([[m[q]['scored_total'] for q in keep] for m in maps],dtype=float)
            value,idx,bound=crossing(recall.mean(axis=1),work.mean(axis=1))
            latency=None
            if idx is not None:
                t=timed[name,budgets[idx]]
                if any(q not in t for q in keep): raise ValueError('missing timed queries')
                latency=np.array([t[q] for q in keep],dtype=float)
            transition_steps={(x['from'],x['to']) for x in gate['filtered_transition_points'] if x['batch']==batch and x['set']==name}
            bracket_transition=idx is not None and idx>0 and (budgets[idx-1],budgets[idx]) in transition_steps
            result[name,batch]={'ids':keep,'k_eff':maps[0][keep[0]]['k_eff'],'recall':recall,'work':work,'budgets':budgets,'W':value,'idx':idx,'upper':bound,'latency':latency,'bracket_transition':bracket_transition}
    return result,gate

def compare(a,b,family,metric='work'):
    common=sorted(set(a)&set(b)); used=[x for x in common if a[x] and b[x] and a[x]['W'] is not None and b[x]['W'] is not None]
    if not used: return {'R':None,'ci95':None,'ci_bonferroni':None,'decision':'not attained','attained':0,'attained_share':0.0,'batches':[],'resamples_not_reached':0}
    for k in used:
        if a[k]['ids']!=b[k]['ids'] or a[k]['k_eff']!=b[k]['k_eff']: raise ValueError('query pairing or k_eff differs')
    def point(item): return item['W'] if metric=='work' else float(np.median(item['latency']))
    ratio=sum(point(a[k]) for k in used)/sum(point(b[k]) for k in used)
    rng=np.random.default_rng(20261204); vals=[]; rejected=0
    for _ in range(10000):
        l=[];r=[]
        for k in used:
            x,y=a[k],b[k]; n=len(x['ids']); z=rng.integers(0,n,n)
            wx=crossing(x['recall'][:,z].mean(axis=1),x['work'][:,z].mean(axis=1))[0] if metric=='work' else float(np.median(x['latency'][z]))
            wy=crossing(y['recall'][:,z].mean(axis=1),y['work'][:,z].mean(axis=1))[0] if metric=='work' else float(np.median(y['latency'][z]))
            if wx is None or wy is None: rejected+=1; break
            l.append(wx);r.append(wy)
        else: vals.append(sum(l)/sum(r))
    if not vals: return {'R':ratio,'decision':'not decidable','resamples_not_reached':rejected}
    ci=np.percentile(vals,[2.5,97.5]).tolist(); level=.05/FAMILY[family]
    bon=np.percentile(vals,[100*level/2,100*(1-level/2)]).tolist()
    decision=('supported' if ratio<=.9 and ci[1]<1 else 'not supported') if family=='F-A' else ('better' if ci[1]<.95 else 'worse' if ci[0]>1.05 else 'equivalent' if ci[0]>=.95 and ci[1]<=1.05 else 'inconclusive')
    bound_a=any(a[k]['upper'] for k in used); bound_b=any(b[k]['upper'] for k in used)
    # A2: an X upper bound makes R an upper bound; a Y upper bound makes it a lower bound.
    before=decision
    if (bound_a and bound_b) or (bound_a and decision not in ('supported','better')) or (bound_b and decision not in ('worse','not supported')):
        decision='not decidable (upper bound)'
    if len(used)/len(common)<.8: decision='descriptive (attainment below 80%)'
    return {'R':ratio,'ci95':ci,'ci_bonferroni':bon,'decision':decision,'decision_before_bound_rule':before,'attained':len(used),'attained_share':len(used)/len(common),'batches':[k[1] for k in used],'resamples_not_reached':rejected,'upper_bound_x':[k[1] for k in used if a[k]['upper']],'upper_bound_y':[k[1] for k in used if b[k]['upper']],'transition_bracket_x':sum(a[k]['bracket_transition'] for k in used),'transition_bracket_y':sum(b[k]['bracket_transition'] for k in used)}

def main():
    p=argparse.ArgumentParser(); p.add_argument('smoke',type=Path); p.add_argument('output',type=Path); args=p.parse_args()
    root=args.smoke.resolve()
    if '/a10-20261202/smoke/' not in str(root): raise ValueError('smoke paths only')
    manifest={line.split(maxsplit=1)[1].removeprefix('./'):line.split(maxsplit=1)[0] for line in (root/'SHA256SUMS').read_text().splitlines()}
    allruns={}; gates={}; cells=[]
    for workload in ('W1','W2'):
        for arm in ARMS:
            run=root/f'run-{workload}-{arm}'/'run'
            if run.is_dir():
                allruns[workload,arm],gates[workload,arm]=load_run(root,run,workload,arm,manifest)
    for workload in ('W1','W2'):
        if (workload,'E1') not in allruns or (workload,'DLI-best') not in allruns: continue
        for family,baseline in [('F-A','E1'),('F-B','HNSW'),('F-B','S-LMI4')]:
            if (workload,baseline) not in allruns: continue
            a,b=allruns[workload,'DLI-best'],allruns[workload,baseline]
            for name in sorted({k[0] for k in a if k[0].startswith(('val_ind_','val_cor_'))}):
                if name.startswith('val_cor_') and workload!='W1': continue
                if workload=='W2' and name=='val_ind_0.003': continue
                aa={k:v for k,v in a.items() if k[0]==name and k[1]>0}; bb={k:v for k,v in b.items() if k[0]==name and k[1]>0}
                for metric in (('work',) if family=='F-A' else ('work','latency')):
                    result=compare(aa,bb,family,metric)
                    if name.startswith('val_cor_'):
                        result['decision']=None
                        result['decision_before_bound_rule']=None
                        result['label']='descriptive (correlated filter)'
                    cells.append({'workload':workload,'set':name,'family':family,'baseline':baseline,'metric':metric,'exploratory':name.startswith('val_cor_'),**result})
    points=[{'workload':w,'arm':arm,'set':name,'batch':batch,'W':point['W'] if point else None,'upper_bound':point['upper'] if point else False} for (w,arm),groups in allruns.items() for (name,batch),point in groups.items()]
    out={'scope':'pipeline check only; validation smoke','smoke':root.name,'seed':20261204,'resamples':10000,'family_sizes':FAMILY,'gates':{f'{w}/{a}':v for (w,a),v in gates.items()},'points':points,'comparisons':cells}
    args.output.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'gates':{k:v['pass'] for k,v in out['gates'].items()},'cells':len(cells)}))

if __name__=='__main__': main()
