"""Fail-closed process I/O snapshots for Task 4.3 memory experiments.

The caller supplies the complete process set and verifies it around each
measurement. This helper cannot discover processes or attribute cache hits;
major page faults count events and must never be reported as bytes read.
"""
from pathlib import Path


def _stat(raw):
    # comm is parenthesised and may itself contain spaces or parentheses.
    end = raw.rfind(')')
    if end < 0: raise ValueError('malformed process stat')
    fields = raw[end + 1:].split()  # field 3 (state) begins at index 0
    if len(fields) < 20: raise ValueError('short process stat')
    faults, start = int(fields[9]), int(fields[19])  # fields 12 and 22
    if faults < 0 or start < 0: raise ValueError('invalid process counters')
    return faults, start


def _read_bytes(raw):
    values = {}
    for line in raw.splitlines():
        if ':' not in line: raise ValueError('malformed process io')
        name, value = line.split(':', 1)
        if name in values: raise ValueError('duplicate process io field')
        values[name] = int(value.strip())
    if 'read_bytes' not in values or values['read_bytes'] < 0:
        raise ValueError('read_bytes unavailable')
    return values['read_bytes']


def snapshot(pids, proc=Path('/proc')):
    """Return per-PID counters, rejecting missing or reused process IDs."""
    pids = list(pids)
    if not pids or any(type(p) is not int or p <= 0 for p in pids) or len(set(pids)) != len(pids):
        raise ValueError('process IDs must be positive, distinct and nonempty')
    rows=[]
    for pid in sorted(pids):
        d=proc/str(pid)
        before,start=_stat((d/'stat').read_text())
        read=_read_bytes((d/'io').read_text())
        after,end=_stat((d/'stat').read_text())
        if start != end or after < before:
            raise ValueError('process changed during snapshot')
        rows.append({'pid':pid,'starttime_ticks':start,'major_faults':after,'read_bytes':read})
    return {'processes':rows,'major_faults':sum(r['major_faults'] for r in rows),
            'read_bytes':sum(r['read_bytes'] for r in rows)}


def delta(before, after):
    """Compute deltas only when the exact process identities remain stable."""
    b = {(r['pid'],r['starttime_ticks']):r for r in before['processes']}
    a = {(r['pid'],r['starttime_ticks']):r for r in after['processes']}
    if not b or len(b) != len(before['processes']) or len(a) != len(after['processes']) or b.keys() != a.keys():
        raise ValueError('process set changed between snapshots')
    rows=[]
    for pid,start in sorted(b):
        prior,new=b[pid,start],a[pid,start]
        faults=new['major_faults']-prior['major_faults']
        read=new['read_bytes']-prior['read_bytes']
        if faults < 0 or read < 0: raise ValueError('process counter decreased')
        rows.append({'pid':pid,'starttime_ticks':start,'major_faults':faults,'read_bytes':read})
    return {'processes':rows,'major_faults':sum(r['major_faults'] for r in rows),
            'read_bytes':sum(r['read_bytes'] for r in rows)}
