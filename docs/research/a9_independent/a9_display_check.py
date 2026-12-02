import json,re,statistics
from pathlib import Path
base=Path('/home/nicoo/work/postgresql-cli-20261128/docs/research/a9_independent/plain_tail_audit_result.json')
audit=json.loads(base.read_text())['rows']
reference=json.loads(Path('/tmp/a9plain_current.json').read_text())['runs']
doc=Path('/tmp/a9review_current.md').read_text().splitlines()
lookup={}
for run in reference:
 key=(('f16q' if run['plan_variant'] else 'primary'),run['dataset'].split('-')[0],run['workload'],run['arm'])
 job=run['job']; vals=[x['fraction'] for x in audit if x['job']==job]
 if len(vals)==20: lookup[key]=(vals,statistics.mean(vals),max(vals))
errors=[]; table=0; notes=0
for num,line in enumerate(doc,1):
 cells=[x.strip() for x in line.strip().strip('|').split('|')]
 if len(cells)==22 and cells[0].startswith(('primary coco','primary llama','f16q llama')):
  variant,dataset,w,arm=cells[0].split(); vals,mean,mx=lookup[(variant,dataset,w,arm)]; table+=1
  for i,(v,s) in enumerate(zip(vals,cells[1:21]),1):
   if f'{v:.2f}'!=s: errors.append([num,'batch',i,s,f'{v:.2f}'])
  if f'{mean:.3f}'!=cells[21]:errors.append([num,'mean',cells[21],f'{mean:.3f}'])
 if 'PU (plain tail mean ' in line:
  dataset='llama' if cells[0].startswith('llama') else cells[0]; w=cells[1]; variant=cells[2]; pair=cells[3]
  arm='HNSW' if 'HNSW' in pair else 'S-LMI4'; vals,mean,mx=lookup[(variant,dataset,w,arm)]
  found=re.search(r'plain tail mean ([0-9.]+), max ([0-9.]+)',line); notes+=1
  if found.groups()!=(f'{mean:.3f}',f'{mx:.3f}'):errors.append([num,'PU',found.groups(),[f'{mean:.3f}',f'{mx:.3f}']])
print(json.dumps({'table_rows':table,'batch_values':table*20,'notes':notes,'mismatches':errors},indent=2))
