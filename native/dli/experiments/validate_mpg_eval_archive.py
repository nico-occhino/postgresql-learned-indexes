"""Read-only acceptance of a complete M-PG evaluation archive.

Checks integrity, all three query passes and nonzero accounting samples. This
is engineering admission, not a released memory-performance comparison.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path


def digest(path):
    h=sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''):h.update(block)
    return h.hexdigest()


def admit(root,requested=96*(1<<30)):
    root=root.resolve();sealed={}
    for line in (root/'SHA256SUMS').read_text().splitlines():
        value,name=line.split(maxsplit=1);path=(root/name).resolve()
        if name in sealed or not path.is_relative_to(root) or digest(path)!=value:
            raise ValueError('unsafe or inconsistent archive checksum')
        sealed[name]=value
    def load(name):
        if './'+name not in sealed:raise ValueError('unsealed evidence: '+name)
        return json.loads((root/name).read_text())
    host=load('cgroup-host.json');container=load('cgroup-container.json')
    if not host['limit_verified'] or host['requested_bytes']!=requested or not container['binding_verified']:
        raise ValueError('missing controller proof')
    observation=container['observation']
    if observation['memory_limit_bytes']!=requested:
        raise ValueError('wrong memory limit')
    if observation['version']==1:
        if observation['memory_plus_swap_limit_bytes']!=requested:raise ValueError('wrong memsw limit')
    elif observation['swap_limit_bytes']!=0:raise ValueError('swap not disabled')
    passes=load('eval/passes.json');gate=load('eval/gate.json')
    if not gate['pass'] or gate['inconsistent_rows']!=0:raise ValueError('query consistency gate failed')
    if passes['cgroup_limit_bytes']!=requested or [p['pass'] for p in passes['passes']]!=[1,2,3]:
        raise ValueError('incomplete passes or wrong evaluated cap')
    if './eval/rows.jsonl' not in sealed:raise ValueError('unsealed rows')
    rows=[json.loads(line) for line in (root/'eval/rows.jsonl').read_text().splitlines()]
    expected={(p['pass'],q) for p in passes['passes'] for q in range(p['queries'])}
    keys=[(r['pass'],r['query']) for r in rows]
    if len(set(keys))!=len(keys) or set(keys)!=expected or any(not r['consistent'] or r['recall30_g1']!=r['build_recall30_g1'] for r in rows):
        raise ValueError('missing, duplicate or inconsistent query rows')
    if any(p['cgroup_peak']['samples']<=0 or p['cgroup_peak']['charged']<=0 or p['cgroup_peak']['anon_plus_shmem']<=0 for p in passes['passes']):
        raise ValueError('missing memory sampling')
    if './server.log' not in sealed or 'database system is shut down' not in (root/'server.log').read_text():
        raise ValueError('server stop evidence missing')
    return {'pass':True,'arm':passes['arm'],'knob':passes['knob'],'queries_checked':len(rows),
            'passes':3,'inconsistent_rows':0,'limit_bytes':requested,'binding_verified':True,
            'memory_sampling_present':True,'files_checked':len(sealed),
            'archive_manifest_sha256':digest(root/'SHA256SUMS'),'rows_sha256':digest(root/'eval/rows.jsonl'),
            'passes_sha256':digest(root/'eval/passes.json')}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--requested-bytes',type=int,default=96*(1<<30))
    a=p.parse_args();a.output.write_text(json.dumps(admit(a.archive,a.requested_bytes),indent=2,sort_keys=True)+'\n')
