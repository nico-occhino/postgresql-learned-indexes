import json,sys
from pathlib import Path
from a10_independent_smoke import ARMS,load_run

root=Path(sys.argv[1]).resolve(); out=Path(sys.argv[2])
if '/a10-20261202/smoke/' not in str(root): raise ValueError('smoke only')
manifest={line.split(maxsplit=1)[1].removeprefix('./'):line.split(maxsplit=1)[0] for line in (root/'SHA256SUMS').read_text().splitlines()}
gates={}
for workload in ('W1','W2'):
    for arm in ARMS:
        run=root/f'run-{workload}-{arm}'/'run'
        if run.is_dir():
            _,gate=load_run(root,run,workload,arm,manifest)
            gates[f'{workload}/{arm}']=gate
out.write_text(json.dumps({'scope':'validation smoke only','gates':gates},indent=2)+'\n')
print(json.dumps({k:{'pass':v['pass'],'filtered_transitions':len(v['filtered_transition_points']),'unexplained':len(v['non_monotone_points'])} for k,v in gates.items()},indent=2))
