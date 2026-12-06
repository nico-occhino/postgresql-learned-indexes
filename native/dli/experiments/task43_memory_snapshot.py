"""Cgroup observations for M-PG; snapshots alone do not prove enforcement.

The caller supplies the independently verified job cgroup directory. Never
substitute host RAM or summed process RSS for the job's charged memory.
"""
from pathlib import Path


def _number(path, optional=False):
    if optional and not path.exists():
        return None
    raw=path.read_text().strip()
    if raw=='max':
        return None
    value=int(raw)
    if value<0:
        raise ValueError('negative cgroup counter')
    return value


def _stats(path):
    result={}
    for line in path.read_text().splitlines():
        key,value=line.split()
        if key in result or int(value)<0:
            raise ValueError('invalid cgroup statistics')
        result[key]=int(value)
    return result


def snapshot(directory):
    directory=Path(directory)
    if (directory/'memory.current').exists():
        stats=_stats(directory/'memory.stat')
        return {'version':2,'charged_bytes':_number(directory/'memory.current'),
                'memory_limit_bytes':_number(directory/'memory.max'),
                'swap_limit_bytes':_number(directory/'memory.swap.max',True),
                'swap_charged_bytes':_number(directory/'memory.swap.current',True),
                'peak_charged_bytes':_number(directory/'memory.peak',True),
                'anonymous_bytes':stats.get('anon'),'file_cache_bytes':stats.get('file'),
                'major_faults':stats.get('pgmajfault'),'stats':stats}
    stats=_stats(directory/'memory.stat')
    return {'version':1,'charged_bytes':_number(directory/'memory.usage_in_bytes'),
            'memory_limit_bytes':_number(directory/'memory.limit_in_bytes'),
            'memory_plus_swap_limit_bytes':_number(directory/'memory.memsw.limit_in_bytes',True),
            'peak_charged_bytes':_number(directory/'memory.max_usage_in_bytes',True),
            'anonymous_bytes':stats.get('total_rss',stats.get('rss')),
            'file_cache_bytes':stats.get('total_cache',stats.get('cache')),
            'major_faults':stats.get('total_pgmajfault',stats.get('pgmajfault')),'stats':stats}


def require_cap(observation, requested_bytes):
    if type(requested_bytes) is not int or requested_bytes<=0:
        raise ValueError('positive requested memory cap required')
    if observation['memory_limit_bytes']!=requested_bytes:
        raise ValueError('memory cap missing or mismatched')
    if observation['version']==1:
        if observation['memory_plus_swap_limit_bytes']!=requested_bytes:
            raise ValueError('memory-plus-swap cap missing or mismatched')
    elif observation['version']==2:
        if observation['swap_limit_bytes']!=0:
            raise ValueError('swap must be disabled inside the total cap')
    else:
        raise ValueError('unsupported cgroup version')
    return True
