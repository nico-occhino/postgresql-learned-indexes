"""Splits of walltime cuts confirmed by PBS after the AG News recovery. Same batches and queries, whole windows only.

CUTS maps a cut window to its job, measured rebuild hours and measured hours per evaluated batch. Each replacement
holds as many batches as fit in 12 planned hours; the request is 1.5 times the plan.
"""
import json
from math import ceil
from pathlib import Path
from pg_recovery_20261215_agnews import make as agnews

# W3 S-LMI: one size for all five, from the slowest job (rebuild extrapolated to batch 19, last batch rounded up).
CUTS = {
    'w3-anchor-W3-20261201-ids-slmi-1-b16-20-q0-1000': ('26516130', 6.2, 3.9),
    'w3-anchor-W3-20261201-mq-slmi-1-b16-20-q0-1000': ('26516131', 6.2, 3.9),
    'w3-anchor-W3-20261205-ids-slmi-1-b16-20-q0-1000': ('26516133', 6.2, 3.9),
    'w3-anchor-W3-20261205-mq-slmi-1-b16-20-q0-1000': ('26516134', 6.2, 3.9),
    'w3-anchor-W3-20261205-ood-slmi-1-b16-20-q0-1000': ('26516135', 6.2, 3.9),
    'a9-dreams-W1-20261206-test-cli-1-b18-20-q0-1000': ('26516416', 0.7, 8.0),
}


def split(w, rebuild, per_batch):
    low, high = map(int, w['batches'].split(':'))
    size = min(high-low-1, int((12-rebuild)/per_batch))
    if size < 1:
        raise ValueError('one batch does not fit in 12 h')
    for lo in range(low, high, size):
        hi = min(lo+size, high)
        hours = round(rebuild+(hi-lo)*per_batch, 2)
        yield dict(w, id=f"{w['stream']}-b{lo}-{hi}-q"+w['queries'].replace(':','-'), batches=f'{lo}:{hi}',
                   hours=hours, request_h=ceil(hours*1.5), priority=hours, replay_node_h=rebuild, chain_h=hours)


def make(cuts=None):
    cuts = CUTS if cuts is None else cuts
    jobs = agnews()
    byid = {w['id']: w for w in jobs}
    out = [w for w in jobs if w['id'] not in cuts]
    for k, (job, rebuild, per_batch) in cuts.items():
        out += split(byid[k], rebuild, per_batch)
    return sorted(out, key=lambda w: (not w['first'],-w['priority'],-w['S'],w['id']))


if __name__ == '__main__':
    folder = Path(__file__).resolve().parents[1]/'docs/research/task43/primary'
    (folder/'windows-v5.json').write_text(json.dumps(make(), sort_keys=True, indent=1)+'\n')
