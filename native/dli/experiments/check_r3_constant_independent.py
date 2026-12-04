"""Independent query-paired check of the R3 Constant-R 50K outputs."""
import json,os,hashlib
from pathlib import Path
import numpy as np
root=Path(os.environ['ROOT'])
archive=root/'postgresql-native-temporal-dli-20261121/runs'
qroot=root/'dli-emma-path-20261120/results/phase3-primary-constant_r-25859940.pbs-m1.metacentrum.cz'
out=root/'postgresql-native-temporal-dli-20261121/r3-constant-analysis-20261204/constant-r-run3.json'
expected=json.loads(out.read_text()); pg={}
for job in ('26249136','26249139','26249140'):
 with (archive/(job+'.pbs-m1.metacentrum.cz')/'replay/rows.jsonl').open() as f:
  for line in f:
   r=json.loads(line)
   if r['panel']=='test' and r['arm']=='e1' and r['setting']==50000:
    key=(r['batch'],r['query'])
    if key in pg: raise ValueError('duplicate postgres row')
    pg[key]=r
points=[]; differences={'recall':[],'scored':[]}; mismatch=[]
for batch in range(21):
 q={}
 with (qroot/f'constant_r-E1/batch_{batch:02d}/rows.jsonl').open() as f:
  for line in f:
   r=json.loads(line)
   if r['set']=='test' and r['policy']=='mdn_code' and r['budget']==50000:
    if r['query'] in q: raise ValueError('duplicate qdrant row')
    q[r['query']]=r
 if set(q)!=set(range(1000)) or any((batch,i) not in pg for i in range(1000)):raise ValueError('missing rows')
 a=[pg[batch,i] for i in range(1000)];b=[q[i] for i in range(1000)]
 differences['recall'].append(np.array([x['recall']-y['recall30']/30 for x,y in zip(a,b)]))
 differences['scored'].append(np.array([x['scored']-y['scored_total'] for x,y in zip(a,b)]))
 p=next(x for x in expected['by_snapshot'] if x['arm']=='e1' and x['batch']==batch)
 pp=next(x for x in p['postgres'] if x['budget']==50000);qq=next(x for x in p['qdrant'] if x['budget']==50000)
 for engine,rows,ref in [('postgres',a,pp),('qdrant',b,qq)]:
  recall=np.mean([x['recall'] if engine=='postgres' else x['recall30']/30 for x in rows]); work=np.mean([x['scored'] if engine=='postgres' else x['scored_total'] for x in rows])
  for name,val in [('recall_at_30',recall),('mean_scored',work)]:
   if not np.isclose(val,ref[name],rtol=1e-12,atol=1e-12):mismatch.append([batch,engine,name,float(val),ref[name]])
def bootstrap(rows):
 rng=np.random.default_rng(20261121); boot=np.zeros(10000)
 for v in rows: boot+=v[rng.integers(0,len(v),size=(10000,len(v)))].mean(axis=1)
 return {'mean':float(np.mean([x.mean() for x in rows])),'ci95':np.percentile(boot/len(rows),[2.5,97.5]).tolist()}
for key,field in [('recall','pg_minus_qdrant_recall'),('scored','pg_minus_qdrant_scored')]:
 got=bootstrap(differences[key]);ref=expected['paired_cross_engine_at_50k']['e1'][field]
 if not np.allclose([got['mean'],*got['ci95']],[ref['mean'],*ref['ci95']],rtol=1e-12,atol=1e-12):mismatch.append([field,got,ref])
 points.append((field,got))
print(json.dumps({'batches':21,'queries_per_batch':1000,'per_batch_mean_checks':84,'bootstrap_checks':dict(points),'mismatches':mismatch,'pass':not mismatch},indent=2))
