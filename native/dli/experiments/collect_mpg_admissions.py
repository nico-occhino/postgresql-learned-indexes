import hashlib
import json
from pathlib import Path
import sys

root=Path(sys.argv[1]);output=Path(sys.argv[2])
jobs=[26374185,26374328,26374329,26374330,26374331]
rows=[]
for job in jobs:
    path=root/f'a10-20261202/mpg-eval-admission-{job}.json'
    raw=path.read_bytes();receipt=json.loads(raw)
    if not receipt['pass'] or receipt['queries_checked']!=192:raise ValueError('incomplete admission')
    rows.append({'job':job,'admission_sha256':hashlib.sha256(raw).hexdigest(),**receipt})
replacement=json.loads((root/'a10-20261202/mpg-dli-best-replacement-26367090.json').read_text())
output.write_text(json.dumps({'status':'PARTIAL: DLI-best replacement pending','admitted_arms':5,
                             'consistent_query_pass_results':sum(r['queries_checked'] for r in rows),
                             'runs':rows,'dli_best_replacement':replacement,
                             'B_final':None,'budget_table_final':False},indent=2,sort_keys=True)+'\n')
