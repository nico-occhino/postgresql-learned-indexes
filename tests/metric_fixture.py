"""Local correctness check of one arm and metric. Synthetic data, disposable server.

python -m tests.metric_fixture SOCKET WORKDIR ARM METRIC DELETES [reuse]
"""
import json
from pathlib import Path
import sys

import numpy as np
import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from native.dli.experiments.make_dpg_main_fixture import build  # noqa: E402
from native.dli.experiments.task43_dpg import run_arm  # noqa: E402
from native.dli.experiments.task43_plan_io import CheckedPlan  # noqa: E402

DIM = {"cosine": 768, "euclid": 1024, "dot": 128}


def main(socket, work, arm, metric, deletes, reuse=""):
    dim, deletes = DIM[metric], int(deletes)
    fixture = Path(work) / f"{arm}-{metric}-{deletes}{reuse}"
    build(fixture, dim=dim, deletes=deletes)
    cfg = json.loads((fixture / "base.json").read_text())
    vectors = np.fromfile(cfg["corpus"], "<f2").reshape(-1, dim)
    if metric != "cosine":
        # Unequal norms and one duplicate row separate the three rankings.
        scale = np.random.default_rng(7).lognormal(0, 0.15, len(vectors))[:, None]
        vectors = (vectors * scale).astype("<f2")
        vectors[12] = vectors[11]
    static = arm in ("slmi", "slmi4")
    cfg.update(arm=arm, metric=metric, matched_cleanup=True, queries=6, query_start=0, query_end=6,
               last_batch=2, page_reuse=bool(reuse),
               grid=[1, 4, 16] if static else [30, 100] if arm == "hnsw" else [500, 2000, 10000])
    plan = CheckedPlan(cfg["plan"]["path"], cfg["plan"]["sha256"])
    zeros = np.zeros(len(vectors), np.int32)
    if static:
        from pg_primary_static import run
        with psycopg.connect(host=socket, user="task43", dbname="postgres", autocommit=True) as db:
            name = f"s_{arm}_{metric}_{deletes}"
            db.execute("DROP DATABASE IF EXISTS " + name)
            db.execute("CREATE DATABASE " + name)
        with psycopg.connect(host=socket, user="task43", dbname=name, autocommit=True, prepare_threshold=None) as db:
            gates = run(db, cfg, plan, vectors, zeros, fixture)
    else:
        with psycopg.connect(host=socket, user="task43", dbname="postgres", autocommit=True) as db:
            db.execute("DROP DATABASE IF EXISTS dpg_" + arm)
        gates = run_arm(cfg, plan, vectors, zeros, zeros, [dict(address=socket, port=5432)], "",
                        psycopg.connect, fixture, log=lambda *a, **k: None)
        with psycopg.connect(host=socket, user="task43", dbname="postgres", autocommit=True) as db:
            db.execute("DROP DATABASE dpg_" + arm)
    rows = [json.loads(line) for line in (fixture / "rows.jsonl").open()]
    recall = {k: round(float(np.mean([r["recall30_g1"] for r in rows if r["budget"] == k])) / 30, 3)
              for k in cfg["grid"]}
    ties = max(len(json.loads(line)["ties"]) for line in (fixture / "oracle.jsonl").open())
    if ties > 40:
        raise ValueError(f"tie set of {ties} rows makes recall meaningless")
    print("PASS", arm, metric, deletes, reuse, gates, recall, "max ties", ties, flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
