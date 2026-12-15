"""15 Dec operational recovery. Keep the v2 stage and all original attempts."""
import json
from pathlib import Path
from pg_primary_plan import make

CUTS = {
    'a9-dreams-W1-20261206-test-cli-1-b6-9-q0-1000': '26508874',
    'a9-dreams-W1-20261206-test-cli-1-b12-15-q0-1000': '26508678',
    'a9-dreams-W1-20261206-test-cli-1-b15-18-q0-1000': '26508654',
    'a9-dreams-W1-20261206-test-e1-1-b18-21-q0-1000': '26516473',
}
DROPS = {
    'a14.3-anchor-W1-20261201-test-cli-2-b1-21-q625-750': '26515952',
    'a14.3-anchor-W1-20261201-test-cli-4-b1-21-q181-272': '26515989',
}
LLAMA = 'a9-llama-128-ip-W1-20261206-test-hnsw-1-b10-20-q0-1000'


def recovery():
    original = {w['id']: w for w in make()}
    jobs = [w for k, w in original.items() if k not in CUTS]
    for k in CUTS:
        w = original[k]
        lo, hi = map(int, w['batches'].split(':'))
        hours, replay = (10, 1) if w['arm'] == 'cli' else (4, 0.25)
        for b in range(lo, hi):
            jobs.append(dict(w, id=f"{w['stream']}-b{b}-{b+1}-q0-1000",
                             batches=f'{b}:{b+1}', hours=hours, request_h=hours*3//2,
                             replay_node_h=replay, priority=hours,
                             chain_h=round(hours+original[w['gate']]['hours'], 6)))
    return sorted(jobs, key=lambda w: (not w['first'], -w['priority'], -w['S'], w['id']))


def diagnostic():
    w, = [w for w in make() if w['id'] == LLAMA]
    name = 'diagnostic-26515988-llama-b17-q805'
    return [dict(w, id=name, first=True, gate=name, batches='17:18', queries='805:806',
                 hours=2, request_h=3, chain_h=2, priority=2, replay_node_h=1.5)]


if __name__ == '__main__':
    folder = Path(__file__).resolve().parents[1]/'docs/research/task43/primary'
    for name, rows in [('windows-v3', recovery()), ('diagnostic-26515988', diagnostic())]:
        (folder/(name+'.json')).write_text(json.dumps(rows, sort_keys=True, indent=1)+'\n')
