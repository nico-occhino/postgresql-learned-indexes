import os,json,hashlib,glob,math,re
root=os.path.join(os.environ['ROOT'],'a10-20261202')
a=root+'/codex-analyzer/independent-primary-20261203/independent_analysis.json'
b=root+'/analysis/a10f-8c36b568b90a-26260691.pbs-m1.metacentrum.cz/primary_A10_F.json'
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for x in iter(lambda:f.read(1024*1024),b''): h.update(x)
 return h.hexdigest()
def key(r,own):
 return (r['workload'],r['set'], 'correlated' if own and r['exploratory'] else r['family'], r['baseline'] if own else r['Y'],r['metric'])
aa=json.load(open(a));bb=json.load(open(b))
A={key(r,True):r for r in aa['comparisons']};B={key(r,False):r for r in bb['comparisons']}
if len(A)!=len(aa['comparisons']) or len(B)!=len(bb['comparisons']): raise ValueError('duplicate keys')
missing_a=sorted(set(B)-set(A));missing_b=sorted(set(A)-set(B)); diffs=[]; decisions=[]; checked=0
for k in sorted(set(A)&set(B)):
 x,y=A[k],B[k]
 for field in ('R','ci95','ci_bonferroni'):
  u,v=x.get(field),y.get(field)
  if u is None or v is None:
   if u!=v: diffs.append([k,field,u,v])
   continue
  for i,(l,r) in enumerate(zip(u if isinstance(u,list) else [u],v if isinstance(v,list) else [v])):
   rel=abs(l-r)/max(abs(l),abs(r),1e-300);checked+=1;diffs.append([k,field,i,rel]) if rel>1e-9 else None
 if k[2]!='correlated' and x.get('decision')!=y.get('decision'): decisions.append([k,x.get('decision'),y.get('decision')])
values=[]
for k in set(A)&set(B):
 for f in ('R','ci95','ci_bonferroni'):
  u,v=A[k].get(f),B[k].get(f)
  if u is not None and v is not None:
   values.extend(abs(l-r)/max(abs(l),abs(r),1e-300) for l,r in zip(u if isinstance(u,list) else [u],v if isinstance(v,list) else [v]))
agreement={'own_sha256':sha(a),'peer_sha256':sha(b),'own_rows':len(A),'peer_rows':len(B),'only_own':missing_b,'only_peer':missing_a,'numeric_fields_checked':checked,'max_relative_all':max(values,default=None),'max_relative_R_ci95':max((abs(l-r)/max(abs(l),abs(r),1e-300) for k in set(A)&set(B) for f in ('R','ci95') for u,v in [(A[k].get(f),B[k].get(f))] if u is not None and v is not None for l,r in zip(u if isinstance(u,list) else [u],v if isinstance(v,list) else [v])),default=None),'mismatches':diffs,'decision_mismatches':decisions,'confirmatory_decisions_checked':sum(k[2]!='correlated' for k in set(A)&set(B)),'gates':{k:v['pass'] for k,v in aa['gates'].items()},'missing':aa['missing']}
F={'DLI-best':1706389156,'HNSW':1667681552,'S-LMI4':1637205850}; base=314380288
shown={
('DLI-best','100'):[1928,1631,5.99,124.6,5.85,7.06,0,.9011],
('DLI-best','050'):[1114,932,735.9,939.2,731.1,924.2,9423,.9011],
('DLI-best','025'):[707,600,1120.1,1341.5,1120.1,1340.2,14703,.9011],
('HNSW','100'):[1891,1467,6.11,9.03,.68,.83,0,.9210],
('HNSW','050'):[1096,942,8.13,11.37,7.97,10.68,23.7,.9210],
('HNSW','025'):[698,550,9.37,12.78,9.56,12.78,26.9,.9210],
('S-LMI4','100'):[1862,1634,3.01,27.25,2.55,3.28,0,.9358],
('S-LMI4','050'):[1081,1085,41.3,57.1,42.4,57.1,1.4,.9358],
('S-LMI4','025'):[691,707,58.3,78.6,57.5,77.9,2.4,.9358]}
out=[]
for d in sorted(glob.glob(root+'/a10_2/eval-*')):
 m=re.search(r'eval-(.+)-b(100|050|025)-(\d+)',os.path.basename(d))
 if not m: continue
 arm,f,job=m.groups();sm=json.load(open(d+'/summary.json'));co=json.load(open(d+'/compare.json'))
 entries={line.split(maxsplit=1)[1].strip().removeprefix('./'):line.split(maxsplit=1)[0] for line in open(d+'/SHA256SUMS') if line.strip()}
 for n in ('summary.json','compare.json','memory-limit.txt','hardware.txt'):
  if entries.get(n)!=sha(d+'/'+n): raise ValueError('checksum mismatch '+d+'/'+n)
 limit=int(open(d+'/memory-limit.txt').read().splitlines()[-1]); frac={'100':1,'050':.5,'025':.25}[f]
 expected=math.ceil((base+frac*F[arm])/(1024**2)); passes={v['pass']:v for v in sm['passes']};p1,p3=passes[1],passes[3]
 vals=[limit/1048576,sm['peak_rss_kib']/1024,p1['p50_ms'],p1['p95_ms'],p3['p50_ms'],p3['p95_ms'],p3['major_faults']/p3['queries'],p3['recall30_g1']]
 exp=shown[arm,f]; tol=[0,.5]+[0.5 * 10**(-len(str(x).split('.')[1])) for x in exp[2:6]]+[.05 if 0<exp[6]<100 else .5,.00005]
 discrepancies=[{'field':i,'actual':v,'display':e} for i,(v,e,t) in enumerate(zip(vals,exp,tol)) if abs(v-e)>t+1e-10]
 if limit!=expected*1048576: discrepancies.append({'field':'budget','actual':limit,'expected':expected*1048576})
 if any(abs(p['recall30_g1']-exp[-1])>.00005 or p['queries']!=1000 for p in passes.values()): discrepancies.append({'field':'pass_recall_or_count'})
 if not (co.get('checked')==3000 and co.get('mismatch_count')==0 and co.get('pass')): discrepancies.append({'field':'compare','actual':co})
 out.append({'arm':arm,'f':frac,'job':job,'values':vals,'expected_limit_mib':expected,'compare_checked':co.get('checked'),'compare_mismatches':co.get('mismatch_count'),'discrepancies':discrepancies,'input_sha256':{n:sha(d+'/'+n) for n in ('summary.json','compare.json','memory-limit.txt','hardware.txt','SHA256SUMS')}})
print(json.dumps({'agreement':agreement,'memory':out},indent=2))
