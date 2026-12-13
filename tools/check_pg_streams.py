"""Verify update and query identities without reading scores."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np


def check(ok, label):
    if not ok:
        raise ValueError(label)


def audit(root):
    pins = Path(__file__).resolve().parents[1] / 'docs/research/task43/stream_plans.sha256'
    uniform = None
    for line in pins.read_text().splitlines():
        digest, rel = line.split()
        path = root / rel
        check(hashlib.sha256(path.read_bytes()).hexdigest() == digest, rel)
        plan = json.loads(path.read_text())
        wl, seed = path.parent.name.split('-')
        shift = wl == 'W3'
        check(plan['seed'] == int(seed) and len(plan['batches']) == (20 if shift else 21), rel)

        def read(name, dtype='<u4'):
            raw = (path.parent / name).read_bytes()
            check(hashlib.sha256(raw).hexdigest() == plan['files'][name], name)
            return np.frombuffer(raw, dtype)

        held = read('holdout_rows.u32') + 1 if shift else None
        live = np.zeros(1000001, bool)
        seen = live.copy()
        panels = {}
        for f in path.parent.rglob('*.query_ids.u64'):
            name = f.relative_to(path.parent).as_posix()
            ids = read(name, '<u8')
            check(len(ids) == len(np.unique(ids)), name)
            if shift and name.startswith("ood"):
                check(not np.isin(ids, held).any() and ids.min() > 0 and ids.max() <= 1000000, name)
            else:
                check(np.isin(ids, held).all() if shift else (ids > 1000000).all(), name)
            panels[name] = ids
        for b, batch in enumerate(plan['batches']):
            prefix = f'batch_{b:02d}/'
            ins = read(prefix + 'insert.u32')
            dels = read(prefix + 'delete.u32') if not shift else []
            expected = 0 if shift or not b else (4500 if wl == 'W4' else 22500)
            check(batch['deletes'] == len(dels) == expected and batch['inserts'] == len(ins), prefix)
            check(not seen[ins].any() and ins.min() > 0, prefix)
            seen[ins] = live[ins] = True
            check(live[dels].all(), prefix)
            live[dels] = False
            active = np.flatnonzero(live).astype('<u4')
            check(hashlib.sha256(active.tobytes()).hexdigest() == batch['live_sha256'], prefix)
            for label in (['mq','ids','ood'] if shift else ['test']):
                query = batch['sets'][label]['queries']
                key = query.replace('queries.f32', 'query_ids.u64')
                check(len(panels[key]) == 1000, key)
                val = key.replace(label + '.', label + '_val.', 1) if shift else 'val.query_ids.u64'
                check(len(panels[val]) == 64 and not np.intersect1d(panels[key], panels[val]).size, val)
        if shift:
            check(not seen[held].any(), 'inserted holdout')
            check(not any(seen[v].any() for v in panels.values()), "inserted query")
        else:
            if uniform is not None:
                check(all(np.array_equal(uniform[k], panels[k]) for k in uniform), 'uniform drift')
            uniform = panels
        print(path.parent.name, len(panels), len(active), 'PASS')


if __name__ == '__main__':
    audit(Path(sys.argv[1]))
