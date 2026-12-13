"""Deterministic synthetic plan for a local D-PG main rehearsal (no real data, no results).

    python -m native.dli.experiments.make_dpg_main_fixture OUTPUT_DIR [--rows N --batch M]

An unfiltered insert-only plan in the A10 layout: 8,000 rows over 3 batches (5,000 + 1,500 + 1,500), a 6-query `test`
set (no stored gold: D-PG computes its own global oracle), no payload fields (main mode uses zero payloads).
Writes OUTPUT_DIR/{corpus.f16, W1/plan.json, base.json}; base.json holds the plan/corpus pins for a main config.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from native.dli.experiments.r3_validation import id_digest

ROWS, QUERIES = 8000, 6


def build(root, rows=ROWS, batch_rows=None, dim=768, deletes=0, changing=False):
    root.mkdir()
    rng = np.random.default_rng(20261207)
    vectors = np.zeros((rows, dim), dtype="<f2")
    vectors[:, :32] = rng.normal(size=(rows, 32)).astype("<f2")
    corpus = root / "corpus.f16"
    vectors.tofile(corpus)
    directory = root / "W1"
    directory.mkdir()
    files = {}

    def put(name, data):
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        files[name] = sha256(data).hexdigest()

    queries = np.zeros((QUERIES, dim), dtype="<f4")
    queries[:, :32] = rng.normal(size=(QUERIES, 32))
    put("test.queries.f32", queries.tobytes())
    live, batches = set(), []
    if batch_rows is None:
        bounds = [(1, 5001), (5001, 6501), (6501, rows + 1)]
    else:  # batch 0 holds one batch, then equal batches (a longer stream for publication and census tests)
        bounds = [(lo, min(lo + batch_rows, rows + 1)) for lo in range(1, rows + 1, batch_rows)]
    for batch, (lo, hi) in enumerate(bounds):
        inserts = list(range(lo, hi))
        live.update(inserts)
        prefix = f"batch_{batch:02d}/"
        put(prefix + "insert.u32", np.array(inserts, dtype="<u4").tobytes())
        removed = sorted(live)[:deletes] if batch else []
        live.difference_update(removed)
        put(prefix + "delete.u32", np.array(removed, dtype="<u4").tobytes())
        qfile = "test.queries.f32"
        if changing:
            qfile = prefix + qfile
            put(qfile, np.roll(queries, batch, axis=0).tobytes())
        batches.append({"index": batch, "inserts": len(inserts), "deletes": len(removed), "live_count": len(live),
                        "live_sha256": id_digest(live),
                        "sets": {"test": {"queries": qfile, "n": QUERIES}}})
    plan = {"synthetic_fixture": True, "scenario": "shift" if changing else ("medium_r" if deletes else "insert_only"), "rows": rows, "seed": 20261207,
            "batches": batches, "files": files}
    path = directory / "plan.json"
    path.write_text(json.dumps(plan, indent=2) + "\n")
    base = {"synthetic_fixture": True, "mode": "main", "set": "test", "eval_batches": [1, len(bounds) - 1],
            "threads": 4,
            "plan": {"path": str(path.resolve()), "sha256": sha256(path.read_bytes()).hexdigest()},
            "corpus": str(corpus.resolve()), "corpus_sha256": sha256(corpus.read_bytes()).hexdigest()}
    (root / "base.json").write_text(json.dumps(base, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--rows", type=int, default=ROWS)
    parser.add_argument("--batch", type=int, default=None)
    a = parser.parse_args()
    build(a.output, a.rows, a.batch)
