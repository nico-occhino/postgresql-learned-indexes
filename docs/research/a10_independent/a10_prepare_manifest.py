"""Translate the author-frozen A10 list to checksummed independent-analysis inputs."""
import hashlib,json,os,sys
from pathlib import Path
def digest(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
 return h.hexdigest()
source=Path(sys.argv[1]); dest=Path(sys.argv[2])
expected='3f4d50c463bb29175f644ef7dd1d1478bfdba6ed9d226ca5146099a44cce7300'
if digest(source)!=expected: raise ValueError('frozen list hash mismatch')
root=Path(os.environ['ROOT']); data=json.loads(source.read_text()); runs=data['runs']
if len(runs)!=14 or sum(len(r['sets']) for r in runs)!=52: raise ValueError('unexpected run/cell count')
chunks=[]
for r in runs:
 p=Path(r['path'].replace(chr(36)+'ROOT',str(root)))
 archive=p.parent; receipt=json.loads((archive/'COMPLETE.json').read_text())
 oracle=json.loads((archive/'oracle.json').read_text())
 if str(r['job']) not in receipt['job'] or not oracle.get('pass'): raise ValueError('receipt/oracle failed '+str(p))
 plan=root/'a10-20261202'/'plans'/r['workload']/'plan.json'
 expected_plan=(archive/'plan.json.sha256').read_text().split()[0]
 if digest(plan)!=expected_plan: raise ValueError('plan hash mismatch '+str(p))
 chunks.append(dict(archive=str(archive),run=p.name,manifest_sha256=digest(archive/'SHA256SUMS'),plan=str(plan),plan_sha256=expected_plan,workload=r['workload'],arm=r['arm'],batches=list(range(21)),sets=r['sets']))
if len({(c['workload'],c['arm'],s) for c in chunks for s in c['sets']})!=52: raise ValueError('duplicate cell')
dest.write_text(json.dumps(dict(source_sha256=expected,chunks=chunks,analysis_batches=list(range(1,21))),indent=2)+'\n')
print('14 runs, 52 distinct cells, receipt and oracle checks pass; manifest SHA256',digest(dest))
