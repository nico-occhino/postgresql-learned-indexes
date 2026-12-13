"""Fresh disposable servers only. One synthetic arm per Python process."""
import json
from pathlib import Path
import sys
import numpy as np
import psycopg
from native.dli.experiments.make_dpg_main_fixture import build
from native.dli.experiments.task43_dpg import run_arm
from native.dli.experiments.task43_plan_io import CheckedPlan

root, arm, dim, deletes, count = sys.argv[1:]
root, dim, deletes, count = Path(root), int(dim), int(deletes), int(count)
fx = root / arm
build(fx, dim=dim, deletes=deletes, changing=not deletes)
cfg = json.loads((fx / 'base.json').read_text())
cfg.update(arm=arm, grid={'hnsw': [30, 100], 'ivfflat': [1, 16]}.get(arm, [1000, 10000]),
           matched_cleanup=True, changing_panel=not deletes, queries=2, ivfflat_lists=16)
plan = CheckedPlan(cfg['plan']['path'], cfg['plan']['sha256'])
vectors = np.fromfile(cfg['corpus'], '<f2').reshape(-1, dim)
zeros = np.zeros(len(vectors), dtype=np.int32)
shards = [dict(address=str(root / str(i)), port=5432) for i in range(count)]
gates = run_arm(cfg, plan, vectors, zeros, zeros, shards, '', psycopg.connect, fx)
if gates['accounting'] != 8 or gates['membership'] != 3 * count:
    raise ValueError(gates)
if arm != 'hnsw' and gates['exhaustive_shard'] != 4 * count:
    raise ValueError(gates)
if deletes and arm in ('ivfflat', 'hnsw'):
    ledgers = [json.loads(l) for l in (fx / 'batches.jsonl').read_text().splitlines()]
    if sum('control_vacuum_s' in r['shards'][0] for r in ledgers) != 2:
        raise ValueError('missing cleanup')
print(arm, dim, deletes, count, gates)
