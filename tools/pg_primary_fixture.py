"""Disposable local rehearsal only, with non-production grids and synthetic queries."""
from pathlib import Path
import json
import sys
from native.dli.experiments.make_dpg_main_fixture import build
from native.dli.experiments.task43_plan_io import CheckedPlan
from pg_primary import run,np

root,arm=sys.argv[1:3]
full=len(sys.argv)>3 and sys.argv[3]=="full"
metric=sys.argv[3] if len(sys.argv)>3 and sys.argv[3] in ('dot','euclid') else 'cosine'
dim={'dot':128,'euclid':1024,'cosine':640}[metric]
fx=Path(root)/arm
build(fx,rows=12000 if full else 10000,batch_rows=10000 if full else 2000,dim=dim,deletes=100,changing=True)
cfg=json.loads((fx/'base.json').read_text())
plan=CheckedPlan(cfg['plan']['path'],cfg['plan']['sha256'])
v=np.fromfile(cfg['corpus'],'<f2').reshape(-1,dim)
cfg.update(arm=arm,metric=metric,matched_cleanup=True,changing_panel=True,ivfflat_lists=16,
           grid=[30,100] if arm=='hnsw' else [1,16] if arm in ('slmi','slmi4','ivfflat') else [1000,20000],
           query_start=1,query_end=3,eval_batches=[2,3,4],last_batch=4)
if full:
    from pg_primary import PROBES
    if arm!='ivfflat': raise ValueError('full fixture only for IVF')
    cfg.update(ivf_build_2g=True,ivfflat_lists=10000,grid=PROBES,last_batch=1,eval_batches=[1])
run(cfg,plan,v,str(Path(root)/'0'),fx)
print('PASS',arm)
