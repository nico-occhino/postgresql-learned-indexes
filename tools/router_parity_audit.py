"""Deterministic Qdrant-file -> PostgreSQL-model router parity audit.

1. Convert the Qdrant v3 router files with the tracked importer and require the
   pinned native model SHA-256 (sisap10m_router_pin.json).
2. For fixed probe vectors (cosine-normalized Float32 corpus rows and queries),
   compare PostgreSQL's in-server ``lmi_research.router_logits`` with the
   independent golden implementation of Qdrant's scalar bias-first loop.
   Reports max |delta|, max ULP distance and top-1 / top-k bucket agreement.

This verifies that the PostgreSQL model computes the same function as the
Qdrant file it was imported from. It does not, and cannot, make two separately
trained routers identical.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "native/lmi/experiments"))
from qdrant_router import load_router, ordered_logits  # noqa: E402


def ulp_distance(a, b):
    ia = a.astype("<f4").view("<i4").astype(np.int64)
    ib = b.astype("<f4").view("<i4").astype(np.int64)
    ia = np.where(ia < 0, np.int64(-2**31) - ia, ia)
    ib = np.where(ib < 0, np.int64(-2**31) - ib, ib)
    return np.abs(ia - ib)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("router_dir", type=Path, help="directory with lmi_router.bin and lmi_state.json")
    p.add_argument("corpus", type=Path, help="Float16LE corpus")
    p.add_argument("queries", type=Path, help="Float32 queries (rows 20-9999)")
    p.add_argument("--dsn", required=True, help="database with CREATE EXTENSION lmi VERSION '0.4'")
    p.add_argument("--corpus-rows", type=int, default=64)
    p.add_argument("--query-rows", type=int, default=64)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    pin = json.loads((ROOT / "native/lmi/experiments/sisap10m_router_pin.json").read_text())
    model, layers, info = load_router(a.router_dir)
    checks = {k: info[k] == pin[k] for k in ("qdrant_router_sha256", "qdrant_state_sha256", "model_sha256")}
    corpus = np.memmap(a.corpus, dtype="<f2", mode="r").reshape(-1, 768)
    queries = np.fromfile(a.queries, "<f4").reshape(-1, 768)
    rng = np.random.default_rng(20261122)
    rows = np.sort(rng.choice(len(corpus), a.corpus_rows, replace=False))
    probes = [("corpus", int(r), corpus[r].astype(np.float32)) for r in rows]
    probes += [("query", 20 + i, queries[i]) for i in np.linspace(0, len(queries) - 1, a.query_rows).astype(int)]
    import psycopg
    max_abs, max_ulp, top1, top4 = 0.0, 0, 0, 0
    with psycopg.connect(a.dsn) as db:
        for kind, row, v in probes:
            x = (v / np.linalg.norm(v.astype(np.float64))).astype(np.float32)
            golden = ordered_logits(x, layers).astype(np.float32)
            text = "[" + ",".join(repr(float(t)) for t in x) + "]"
            native = np.asarray(db.execute("SELECT lmi_research.router_logits(%s, %s::vector)",
                                           (model, text)).fetchone()[0], dtype=np.float32)
            if native.shape != golden.shape:
                raise ValueError(f"logit shape mismatch for {kind} {row}")
            max_abs = max(max_abs, float(np.max(np.abs(native - golden))))
            max_ulp = max(max_ulp, int(ulp_distance(native, golden).max()))
            top1 += int(np.argmax(native) == np.argmax(golden))
            top4 += int(set(np.argsort(-native, kind="stable")[:4]) == set(np.argsort(-golden, kind="stable")[:4]))
    report = {"pin_checks": checks, "probes": len(probes), "max_abs_logit_delta": max_abs,
              "max_ulp_delta": max_ulp, "top1_agreement": top1 / len(probes),
              "top4_set_agreement": top4 / len(probes),
              "status": "passed" if all(checks.values()) and top1 == len(probes) else "failed"}
    text = json.dumps(report, indent=2)
    if a.out:
        a.out.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
