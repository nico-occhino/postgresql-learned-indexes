"""Deterministic resource scenarios, not measurements or permission to submit."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from math import ceil
import argparse
import json
from pathlib import Path
from pg_capacity import BASE, DPG

DATA = ['imagenet-align-640-normalized','arxiv-nomic-768-normalized',
        'landmark-nomic-768-normalized','coco-nomic-768-normalized','dreams']


def streams():
    for wl in ('W3','W4','W5'):
        for seed in ([20261201,20261205] if wl=='W3' else [20261201]):
            for panel in (['mq','ids','ood'] if wl=='W3' else ['test']):
                for arm in ('e1','dli_best','slmi','ivfflat','hnsw'):
                    yield wl.lower(), 'anchor', wl, seed, panel, arm, 1
    for dataset in DATA:
        for wl in ('W1','W2'):
            for arm in ('e1','dli_best','slmi4','hnsw','cli','ccli'):
                yield 'a9',dataset,wl,20261206,'test',arm,1
    for dataset in ('agnews-mxbai-1024-euclidean','llama-128-ip'):
        for wl in ('W1','W2'):
            yield 'a9',dataset,wl,20261206,'test','hnsw',1
    for arm in ('cli','ccli','hnsw'):
        for s in ([2,4] if arm=='hnsw' else [1,2,4]):
            yield 'a14.3','anchor','W1',20261201,'test',arm,s


def windows(key, target, factor=1):
    study,dataset,wl,seed,panel,arm,s = key
    stream = '-'.join(map(str,key))
    def row(lo,hi,q,r,raw,replay):
        hours=raw/3600
        if hours>12.000001 or ceil(1.5*hours)>22:
            raise ValueError(stream)
        return dict(study=study,dataset=dataset,workload=wl,seed=seed,panel=panel,
                    arm=arm,S=s,stream=stream,id=f'{stream}-b{lo}-{hi}-q{q}-{r}',
                    batches=f'{lo}:{hi}',queries=f'{q}:{r}',hours=round(hours,6),
                    request_h=ceil(hours*1.5),replay_node_h=round(replay*s/3600,6))
    if study=='a14.3':
        # Reconstruct the entire stream per independent query slice.
        if arm=='hnsw':
            setup,query={2:(4.50/4,13.82/2),4:(6.18/8,31.45/4)}[s]
            setup=setup*3600+120
        else:
            init,updates,final=BASE[arm]
            setup=120+init+updates
            query=DPG[{1:0,2:1,4:2}[s]][2]*final/BASE['dli_best'][2]/s
        query*=3600*factor
        width=int((target*3600-setup)*1000/query)
        if width<1:
            raise ValueError('infeasible query split')
        count=max(2,ceil(1000/width))
        for i in range(count):
            q,r=i*1000//count,(i+1)*1000//count
            yield row(1,21,q,r,setup+query*(r-q)/1000,setup if i else 0)
        return
    end=20 if wl=='W3' else 21
    if arm.startswith('slmi'):
        # Scenario reserve from the 13 December budget. No production-scale timing yet.
        init,updates,query=600,3600,(48*3600-4200)/end
    else:
        init,updates,query=BASE[arm]
        if wl in ('W2','W4','W5'):
            if arm=='hnsw': updates=8200
            if arm=='ivfflat': updates=110
    query*=factor
    def prefix(b):
        if b<0: return 0
        return init+updates*(b//4/5 if arm=='slmi4' else b/(end-1))
    # Fill each independent interval up to the target, including replay.
    lo=0
    while lo<end:
        def cost(hi):
            return 120+prefix(hi-1)+query*(hi-lo)
        hi=lo+1
        while hi<end and cost(hi+1)<=3600*target:
            hi+=1
        yield row(lo,hi,0,1000,cost(hi),120+prefix(lo-1) if lo else 0)
        lo=hi


def group(w):
    return w['study'],w['arm']


# 14 December 2026 amendment (timing only, never results): query-time correction factors measured from the cut
# gate windows. A14.3 CLI S=1 gate: planned 2.25 h, needed about 4.3 h (x1.9, rounded up to 2.2 and also applied to
# C-CLI, same model). A9 HNSW gate (AG News 1024-d): planned 1.87 h, needed about 4.0 h (x2.1, rounded up to 2.5).
# Every other group keeps factor 1, so its window ids are unchanged.
GROUP_FACTOR = {('a14.3','cli'): 2.2, ('a14.3','ccli'): 2.2, ('a9','hnsw'): 2.5}


def make(target=12,factor=1,fast_gate=True):
    jobs=[j for key in streams() for j in windows(key,target,factor*GROUP_FACTOR.get((key[0],key[5]),1))]
    groups=defaultdict(list)
    for w in jobs: groups[group(w)].append(w)
    for items in groups.values():
        if fast_gate:
            w=min((j for j in items if j['batches'].startswith('0:') or j['study']=='a14.3'),
                  key=lambda j:(j['hours'],j['id']))
            # Split the first slice, retaining the entire query panel across parts.
            lo,hi=map(int,w['queries'].split(':'))
            if w['study']=='a14.3':
                setup=next(j['replay_node_h']/j['S'] for j in items
                           if j['stream']==w['stream'] and j['replay_node_h'])
            else:
                arm=w['arm']
                query=(BASE[arm][2] if arm in BASE else (48*3600-4200)/int(20 if w['study']=='w3' else 21))
                setup=w['hours']-int(w['batches'].split(':')[1])*query*factor*GROUP_FACTOR.get(group(w),1)/3600
            cut=lo+max(1,(hi-lo)//10)
            items.remove(w)
            jobs.remove(w)
            for a,b in [(lo,cut),(cut,hi)]:
                raw=setup+(w['hours']-setup)*(b-a)/(hi-lo)
                j=dict(w,id=w['id'].rsplit('-q',1)[0]+f'-q{a}-{b}',queries=f'{a}:{b}',
                       hours=round(raw,6),request_h=ceil(raw*1.5),
                       replay_node_h=w['replay_node_h'] if a==lo else round(setup*w['S'],6))
                items.append(j)
                jobs.append(j)
        gate=min(items,key=lambda w:(w['hours'],w['id']))
        for w in items:
            w['first']=w is gate
            w['gate']=gate['id']
            w['chain_h']=round(w['hours']+(0 if w is gate else gate['hours']),6)
        gate['priority']=max(w['chain_h'] for w in items)
        for w in items:
            if w is not gate: w['priority']=w['hours']
    return sorted(jobs,key=lambda w:(not w['first'],-w['priority'],-w['S'],w['id']))


def eligible(jobs,done,blocked,occupied,free):
    for w in jobs:
        if w['id'] in done or w['id'] in occupied or group(w) in blocked: continue
        if not w['first'] and w['gate'] not in done: continue
        if w['S']<=free:
            free-=w['S']
            yield w


def simulate(jobs,nodes,cluster_cap=48):
    now=0
    active={}
    done=set()
    while len(done)<len(jobs):
        free=nodes-sum(j['S'] for t,j in active.values())
        multi=cluster_cap-sum(j['S'] for t,j in active.values() if j['study']=='a14.3')
        for w in eligible(jobs,done,set(),active,10**9):
            if w['S']>free: continue
            if w['study']=='a14.3':
                if w['S']>multi: continue
                multi-=w['S']
            active[w['id']]=(now+w['hours'],w)
            free-=w['S']
            if free==0: break
        if not active: raise ValueError('unschedulable')
        now=min(t for t,_ in active.values())
        for name,(t,w) in list(active.items()):
            if t<=now:
                done.add(name)
                del active[name]
    return now


def stats(jobs):
    return dict(jobs=len(jobs),node_h=round(sum(w['hours']*w['S'] for w in jobs),2),
                requested_node_h=sum(w['request_h']*w['S'] for w in jobs),
                replay_node_h=round(sum(w['replay_node_h'] for w in jobs),2),
                longest_h=max(w['hours'] for w in jobs),critical_h=max(w['chain_h'] for w in jobs))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path)
    p.add_argument('--start',default='2026-12-14T09:00:00+00:00')
    args=p.parse_args()
    start=datetime.fromisoformat(args.start).astimezone(timezone.utc)
    choices=[]
    for target in (6,7,8,9,10,11,12):
        jobs=make(target,fast_gate=True)
        times=[simulate(jobs,n) for n in (100,60)]
        print(target,stats(jobs),[round(t,2) for t in times])
        choices.append((*times,target))
    _,_,target=min(choices)
    jobs=make(target,fast_gate=True)
    for name in sorted({w['study'] for w in jobs}):
        print(name,stats([w for w in jobs if w['study']==name]))
    for n in (100,60):
        print(n,start+timedelta(hours=simulate(jobs,n)))
    if args.out:
        args.out.mkdir(exist_ok=True,parents=True)
        (args.out/'windows.json').write_text(json.dumps(jobs,sort_keys=True,indent=1)+'\n')
        with (args.out/'chains.tsv').open('w') as f:
            print('stream','windows','nodes','longest_h','chain_h','node_h','replay_node_h',sep='\t',file=f)
            for key in sorted({w['stream'] for w in jobs}):
                items=[w for w in jobs if w['stream']==key]
                x=stats(items)
                print(key,len(items),items[0]['S'],x['longest_h'],x['critical_h'],x['node_h'],x['replay_node_h'],sep='\t',file=f)
