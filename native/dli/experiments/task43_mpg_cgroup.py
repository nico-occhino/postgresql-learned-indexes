"""Resolve PBS accounting on the host and verify its read-only container bind.

Container cgroup mount/namespace layouts need not expose the host membership
path. Resolve that path before entering the image; bind only the verified job
directory. Never substitute host RAM or process RSS for charged job memory.
"""
import argparse
import json
from pathlib import Path
import sys

if __package__:
    from .task43_cgroup_probe import memory_cgroup, walk_up_to_limit
    from .task43_memory_snapshot import snapshot, require_cap
else:
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from task43_cgroup_probe import memory_cgroup, walk_up_to_limit
    from task43_memory_snapshot import snapshot, require_cap


def identity(directory):
    stat=Path(directory).stat()
    return {'device':stat.st_dev,'inode':stat.st_ino}


def discover(requested,proc_self=Path('/proc/self/cgroup'),root=Path('/sys/fs/cgroup')):
    leaf=memory_cgroup(proc_self,root)
    directory,observation=walk_up_to_limit(leaf,requested)
    require_cap(observation,requested)
    return directory,{'requested_bytes':requested,'version':observation['version'],
                      'identity':identity(directory),'limit_verified':True,
                      'observation':{k:v for k,v in observation.items() if k!='stats'}}


def verify_binding(directory,proof,requested):
    if not proof.get('limit_verified') or proof['requested_bytes']!=requested:
        raise ValueError('host cgroup proof/request mismatch')
    if identity(directory)!=proof['identity']:
        raise ValueError('container directory is not the verified host cgroup')
    observation=snapshot(directory)
    require_cap(observation,requested)
    if observation['version']!=proof['version']:
        raise ValueError('host/container cgroup version mismatch')
    return observation


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--requested-bytes',required=True,type=int)
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--path-output',type=Path)
    p.add_argument('--directory',type=Path)
    p.add_argument('--host-proof',type=Path)
    a=p.parse_args()
    if a.directory:
        if not a.host_proof: p.error('--host-proof required for binding verification')
        obs=verify_binding(a.directory,json.loads(a.host_proof.read_text()),a.requested_bytes)
        a.output.write_text(json.dumps({'binding_verified':True,'observation':obs},indent=2)+'\n')
    else:
        if not a.path_output:p.error('--path-output required for host discovery')
        directory,proof=discover(a.requested_bytes)
        a.output.write_text(json.dumps(proof,indent=2)+'\n')
        a.path_output.write_text(str(directory.resolve())+'\n')
