"""Prepare measured B and exact MiB budgets; never freeze or submit a run.

Run read-only on MetaCentrum after all six full-memory evaluations pass.
Only small metadata and admitted evaluation rows are read, not snapshot tar
payloads. Evaluation jobs already verified the full build/snapshot archives.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

if __package__:
    from .validate_mpg_eval_archive import admit
    from .task43_memory_budget import budget_table
else:
    # -I removes the script directory; add only this pinned tool directory.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from validate_mpg_eval_archive import admit
    from task43_memory_budget import budget_table

SETTINGS={'shared_buffers':'256MB','work_mem':'4MB','maintenance_work_mem':'256MB',
          'effective_cache_size':'1GB','jit':'off'}
ARMS={'e1','dli_best','ivfflat','hnsw','cli','ccli'}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verified_footprint(build):
    entries={}
    for line in (build/'SHA256SUMS').read_text().splitlines():
        value,name=line.split(maxsplit=1)
        if name.startswith('./'):name=name[2:]
        if name in entries:raise ValueError('duplicate build checksum path')
        entries[name]=value
    def checked(path):
        relative=path.relative_to(build).as_posix()
        if relative not in entries or digest(path)!=entries[relative]:
            raise ValueError('unsealed or altered footprint metadata')
        return path.read_text()
    footprints=list((build/'nodes').glob('*.F-bytes.txt'))
    if len(footprints)!=1:raise ValueError('requires one-node base snapshot')
    fpath=footprints[0];node=fpath.name.removesuffix('.F-bytes.txt')
    reported=int(checked(fpath).strip())
    listing=build/'nodes'/f'{node}.snapshot-files.txt'
    total=0;seen=set()
    for line in checked(listing).splitlines():
        size,name=line.split(maxsplit=1);size=int(size)
        if size<0 or name in seen or not name.startswith('./') or name.startswith('./pg_wal/') or '..' in Path(name).parts:
            raise ValueError('invalid snapshot footprint listing')
        seen.add(name);total+=size
    if total!=reported or total<=0:raise ValueError('footprint sum mismatch')
    snapshot_digest=checked(build/'nodes'/f'{node}.snapshot.sha256').split()[0]
    return {'bytes':total,'files':len(seen),'footprint_metadata_sha256':digest(fpath),
            'file_list_sha256':digest(listing),'snapshot_sha256':snapshot_digest,
            'base_manifest_sha256':digest(build/'SHA256SUMS')}


def prepare(root,manifest,revision):
    records=json.loads(manifest.read_text())['runs']
    if len(records)!=6 or {r['arm'] for r in records}!=ARMS:raise ValueError('all six arms required')
    result=[]
    for record in records:
        arm=record['arm'];job=record['job'];knob=record['knob'];base=record['base_job']
        run=root/f'a10-20261202/mpg-eval-{arm}-k{knob}-{job}.pbs-m1.metacentrum.cz'
        admission=admit(run)
        if admission['queries_checked']!=192:raise ValueError('requires three complete 64-query passes')
        passes=json.loads((run/'eval/passes.json').read_text())
        if passes['settings']!=SETTINGS or passes['batch']!=20 or passes['set']!='val':
            raise ValueError('unexpected settings/cohort/snapshot')
        build=root/f'a10-20261202/dpg-mpg-base-S1-{arm}-{base}.pbs-m1.metacentrum.cz'
        footprint=verified_footprint(build)
        if (run/'snapshot.sha256').read_text().strip()!=footprint['snapshot_sha256']:
            raise ValueError('evaluation/base snapshot hash mismatch')
        peaks=[p['cgroup_peak']['anon_plus_shmem'] for p in passes['passes']]
        result.append({'arm':arm,'job':job,'knob':knob,'base_job':base,'admission':admission,
                       'peak_anon_plus_shmem_bytes':max(peaks),'per_pass_peak_anon_plus_shmem_bytes':peaks,
                       'footprint':footprint,'settings':passes['settings'],
                       'cold_pass':passes['passes'][0],'warm_pass':passes['passes'][2]})
    b=max(r['peak_anon_plus_shmem_bytes'] for r in result)
    owner=[r['arm'] for r in result if r['peak_anon_plus_shmem_bytes']==b]
    error=None
    try:
        for r in result:r['budgets']=budget_table(b,r['footprint']['bytes'],shared_buffers_bytes=256*(1<<20))
    except ValueError as exc:
        error=str(exc)
        for r in result:r.pop('budgets',None)
    return {'source_revision':revision,'input_manifest_sha256':digest(manifest),
            'status':'DRAFT: ready for author review' if error is None else 'BLOCKED: registered budget feasibility rule',
            'all_six_evaluations_admitted':True,'query_pass_results_checked':1152,
            'B_bytes':b,'B_source_arms':owner,'B_definition':'max sampled anonymous plus shared memory over all six arms and three passes; file cache excluded',
            'F_definition':'sum of stopped snapshot regular-file bytes excluding pg_wal; snapshot bytes matched to evaluation',
            'budget_formula':'ceil_MiB(B + f*F), f in {1, 1/2, 1/4}',
            'feasibility_error':error,'runs':result,'frozen':False,'capped_jobs_authorized':False,
            'limitations':['64 validation queries per pass, 100K base snapshot',
                           '10 Hz sampled peaks can miss short spikes; setup/restore phases are not B samples',
                           'hosts vary; within-arm cold/warm description, no cross-host latency superiority claim',
                           'separate peer cross-check and author freeze required before capped evaluation']}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('root',type=Path);p.add_argument('manifest',type=Path)
    p.add_argument('output',type=Path);p.add_argument('--revision',required=True)
    a=p.parse_args();a.output.write_text(json.dumps(prepare(a.root,a.manifest,a.revision),indent=2,sort_keys=True)+'\n')
