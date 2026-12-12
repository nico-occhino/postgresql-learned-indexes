"""Synthetic plan for the A15-PG local rehearsal: large enough that its batches publish and its statements take time.

    python -m tools.make_a15pg_fixture OUT [--rows N]      (or: python tools/make_a15pg_fixture.py OUT)

A constant-R-like plan in the A10 format read by CheckedPlan/PlanReplay: batch 0 inserts 60% of N rows; batch 1
inserts the next 20% and deletes the first f of rows; batch 2 inserts the last 20% and deletes the next f
(--delete-fraction f, default 0.1). Vectors are
seeded Gaussian (768 dimensions, Float16); 20 seeded queries in `val.queries.f32`. No results, no gold: the A15-PG
oracle is brute force over the live heap.
"""
import argparse
import json
import sys
from hashlib import sha256
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from native.dli.experiments.r3_validation import id_digest  # noqa: E402


def build(root, rows, delete_fraction=0.1, same_batch=0.0):
    root.mkdir()
    rng = np.random.default_rng(20261211)
    vectors = rng.normal(size=(rows, 768)).astype("<f2")
    corpus = root / "corpus.f16"
    vectors.tofile(corpus)
    directory = root / "W2"
    directory.mkdir()
    files = {}

    def put(name, data):
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        files[name] = sha256(data).hexdigest()

    put("payload_r.u16", (np.arange(1, rows + 1, dtype=np.uint64) * 137 % 10000).astype("<u2").tobytes())
    put("payload_rc.u16", (np.arange(rows) % 100).astype("<u2").tobytes())
    put("val.queries.f32", rng.normal(size=(20, 768)).astype("<f4").tobytes())
    a, b = int(rows * 0.6), int(rows * 0.8)
    c, d = int(rows * delete_fraction), int(rows * 2 * delete_fraction)
    if d > a:
        raise SystemExit("delete fraction too large")
    spans = [(range(1, a + 1), range(0)), (range(a + 1, b + 1), range(1, c + 1)), (range(b + 1, rows + 1), range(c + 1, d + 1))]
    if same_batch:
        # As the 1M W2 plan: each later batch also deletes a share of the rows it inserts itself.
        k = int((b - a) * same_batch)
        # the last rows each batch inserts, which a kill during the batch's inserts leaves uncommitted
        spans[1] = (spans[1][0], list(spans[1][1]) + list(range(b - k + 1, b + 1)))
        spans[2] = (spans[2][0], list(spans[2][1]) + list(range(rows - k + 1, rows + 1)))
    live, batches = set(), []
    for index, (inserts, deletes) in enumerate(spans):
        live.update(inserts)
        live.difference_update(deletes)
        put(f"batch_{index:02d}/insert.u32", np.array(list(inserts), dtype="<u4").tobytes())
        put(f"batch_{index:02d}/delete.u32", np.array(list(deletes), dtype="<u4").tobytes())
        batches.append({"index": index, "inserts": len(inserts), "deletes": len(deletes), "live_count": len(live),
                        "live_sha256": id_digest(live), "sets": {}})
    plan = {"synthetic_fixture": True, "scenario": "constant_r", "rows": rows, "seed": 20261211, "batches": batches,
            "files": files, "payload_fields": [{"key": f, "file": f"payload_{f}.u16", "sha256": files[f"payload_{f}.u16"]}
                                               for f in ("r", "rc")]}
    (directory / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output", type=Path)
    ap.add_argument("--rows", type=int, default=200000)
    ap.add_argument("--delete-fraction", type=float, default=0.1)
    ap.add_argument("--same-batch-delete", type=float, default=0.0,
                    help="share of each later batch's own inserts it also deletes (the 1M W2 plan: about 0.31)")
    a = ap.parse_args()
    build(a.output, a.rows, a.delete_fraction, a.same_batch_delete)
