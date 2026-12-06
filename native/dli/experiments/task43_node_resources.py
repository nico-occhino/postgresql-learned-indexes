"""Per-node scratch and port gates for a PBS PostgreSQL research cluster."""
import argparse
import json
import os
from pathlib import Path
import pwd
import re
import socket
import subprocess

JOB_NUMBER = re.compile(r"^([0-9]+)(?:\..*)?$")


def numeric_job_id(job_id):
    match = JOB_NUMBER.fullmatch(job_id)
    if not match:
        raise ValueError("invalid PBS job id")
    return int(match.group(1))


def job_ports(job_id):
    """Use one reproducible triple per job; a live bind test is still required."""
    base = 20000 + 3 * (numeric_job_id(job_id) % 3000)
    return {'postgres': base, 'coordinator': base + 1, 'probe': base + 2}


def local_scratch(job_id, *, user=None, roots=None):
    """Resolve scratch on this node, never from another node's SCRATCHDIR."""
    number = numeric_job_id(job_id)
    user = user or pwd.getpwuid(os.getuid()).pw_name
    roots = roots or (Path('/scratch.ssd'), Path('/scratch/local.ssd'))
    # MetaCentrum can retain the server's short name in job scratch, e.g.
    # job_123.pbs-m1. Use exact names derived from this job, never a prefix
    # glob that could select another allocation or a stale directory.
    suffix = job_id.split('.', 1)[1] if '.' in job_id else None
    names = {f'job_{number}'}
    if suffix:
        names.add(f'job_{number}.{suffix}')
        names.add(f'job_{number}.{suffix.split(".", 1)[0]}')
    matches = set()
    for root in roots:
        owner_root = (Path(root) / user).resolve()
        for name in names:
            path = (owner_root / name).resolve()
            if path.parent != owner_root:
                continue
            if path.is_dir() and os.access(path, os.W_OK | os.X_OK):
                matches.add(path)
    if len(matches) != 1:
        raise FileNotFoundError(f'expected one writable local scratch for job {number}; found {len(matches)}')
    return matches.pop()



def require_free_ports(ports):
    """Check every local listener address before starting PostgreSQL."""
    sockets = []
    try:
        for port in ports.values():
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sockets.append(s)
            s.bind(('0.0.0.0', port))
    finally:
        for s in sockets:
            s.close()


def probe(job_id):
    scratch = local_scratch(job_id)
    ports = job_ports(job_id)
    require_free_ports(ports)
    model = subprocess.check_output(['lscpu'], text=True)
    names = [line.split(':', 1)[1].strip() for line in model.splitlines()
             if line.startswith('Model name:')]
    if len(names) != 1 or not names[0]:
        raise ValueError('CPU model unavailable')
    return {'host': socket.getfqdn(), 'cpu_model': names[0],
            'scratch': str(scratch), 'ports': ports}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--job-id', required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    result = probe(a.job_id)
    with a.output.open('x') as out:
        json.dump(result, out, indent=2)
        out.write('\n')


if __name__ == '__main__':
    main()
