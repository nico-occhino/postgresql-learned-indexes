"""One independent primary window, with a sealed list and immutable plan inputs."""
import json
from pathlib import Path
import sys
import numpy as np
import psycopg
from pg_stream_pilot import CANDIDATES,HNSW,inputs
from pg_primary_static import run as static
from native.dli.experiments.task43_dpg import run_arm

PROBES=[1,2,4,8,16,32,64,128,256,512,1024,2048,4096,8192,10000]


def run(cfg,checked,vectors,socket,out):
    arm=cfg['arm']
    a=out/arm
    a.mkdir()
    (out/f'config-{arm}.json').write_text(json.dumps(cfg))
    z=np.zeros(len(vectors),np.int32)
    if arm in ('slmi','slmi4'):
        with psycopg.connect(host=socket,user='task43',dbname='postgres',autocommit=True,prepare_threshold=None) as db:
            gates=static(db,cfg,checked,vectors,z,a)
    else:
        gates=run_arm(cfg,checked,vectors,z,z,[dict(address=socket,port=5432)],'',psycopg.connect,a)
    n=len(cfg['eval_batches'])*(cfg['query_end']-cfg['query_start'])
    if cfg.get('empty_ivf_20261215'):
        from pg_ivf_empty import validate
        validate(a,cfg)
    k=len(cfg['grid'])
    if gates!=dict(membership=cfg['last_batch']+1,accounting=n*k,named_plans=k*len(cfg['eval_batches']),
                   global_oracle_independent=n,exhaustive_global=0 if arm=='hnsw' else n,
                   exhaustive_shard=0 if arm=='hnsw' else n):
        raise ValueError(gates)
    (a/'gates.json').write_text(json.dumps(dict(arm=arm,S=1,counts=gates,**{'pass':True})))
    (a/'driver_complete.json').write_text(json.dumps(dict(complete=True)))


def main(root,window,socket,out):
    w,=[j for j in json.loads(Path('/inputs/windows.json').read_text()) if j['id']==window]
    if w['study'] not in ('w3','w4','w5','a9') or w['S']!=1:
        raise ValueError('wrong launcher')
    stream=(w['dataset']+'-'+w['workload'] if w['study']=='a9' else w['workload']+'-'+str(w['seed']))
    arm=w['arm']
    checked,vectors,_=inputs(root,stream,arm,primary=True)
    lo,hi=map(int,w['batches'].split(':'))
    q,r=map(int,w['queries'].split(':'))
    if checked.plan['seed']!=w['seed'] or not 0<=q<r<=1000 or not 0<=lo<hi<=len(checked.plan['batches']):
        raise ValueError('window differs from plan')
    for b in range(hi):
        if checked.plan['batches'][b]['sets'][w['panel']]['n']!=1000:
            raise ValueError('panel size')
    metric={'agnews-mxbai-1024-euclidean':'euclid','llama-128-ip':'dot'}.get(w['dataset'],'cosine')
    cfg=dict(arm=arm,metric=metric,ivf_build_mem='8GB' if arm=='ivfflat' else None,set=w['panel'],threads=4,matched_cleanup=True,changing_panel=True,
             last_batch=hi-1,eval_batches=list(range(lo,hi)),query_start=q,query_end=r,
             ivfflat_lists=10000,grid=HNSW if arm=='hnsw' else PROBES if arm in
             ('ivfflat','slmi','slmi4') else CANDIDATES)
    if arm == 'ivfflat':
        from pg_ivf_empty import REPLACES
        if window in REPLACES:
            cfg['empty_ivf_20261215'] = True
    if window == 'diagnostic-26515988-llama-b17-q805':
        cfg['diagnostic_ip'] = True
    run(cfg,checked,vectors,socket,out)


if __name__=='__main__':
    out=Path(sys.argv[4])
    try:
        main(Path(sys.argv[1]),sys.argv[2],sys.argv[3],out)
    except Exception as exc:
        (out/'FAILED.json').write_text(json.dumps({'error':repr(exc)}))
        raise
