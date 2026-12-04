"""Exercise the PBS worker launcher only; this does not start PostgreSQL."""
import argparse
import json
from pathlib import Path
import subprocess
try:
    from .task43_pbs_nodes import leader_slots, worker_commands
except ImportError:  # standalone staged execution
    from task43_pbs_nodes import leader_slots, worker_commands


def run_gate(nodefile, worker, logs, runner=subprocess.run):
    leaders = leader_slots(nodefile, 2)
    logdir = Path(logs)
    # Refuse stale output: a previous host log must never count as a new pass.
    logdir.mkdir(parents=True, exist_ok=False)
    commands = worker_commands(nodefile, 2, worker, str(logdir.resolve()), ['/bin/hostname', '-s'])
    records = []
    for (host, rank), cmd in zip(leaders, commands):
        result = runner(cmd, capture_output=True, text=True, timeout=120)
        log = logdir / (host + '.log')
        content = log.read_text() if log.is_file() else ''
        expected = host.split('.', 1)[0]
        passed = (result.returncode == 0 and
                  ('worker host verified: ' + expected) in content and
                  'worker finished with status=0' in content and
                  expected in content.splitlines())
        records.append({'host': host, 'rank': rank, 'returncode': result.returncode,
                        'log_present': log.is_file(), 'pass': passed})
    return {'pass': len(records) == 2 and all(r['pass'] for r in records), 'workers': records}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--nodefile', type=Path, required=True)
    p.add_argument('--worker', required=True)
    p.add_argument('--logs', required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    result = run_gate(a.nodefile.read_text(), a.worker, a.logs)
    with a.output.open('x') as out:
        json.dump(result, out, indent=2); out.write('\n')
    if not result['pass']: raise SystemExit(1)

if __name__ == '__main__': main()
