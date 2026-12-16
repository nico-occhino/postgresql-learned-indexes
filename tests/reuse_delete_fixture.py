"""Page reuse with deletes: every reuse level against reuse off. Synthetic data, disposable server.

python -m tests.reuse_delete_fixture SOCKET WORKDIR
Deletes are large enough for DLI-best to publish vacuum generations between ordinary publications.
"""
import json
from pathlib import Path
import sys

import numpy as np
import psycopg

from native.dli.experiments.make_dpg_main_fixture import build
from native.dli.experiments.task43_dpg import run_arm
from native.dli.experiments.task43_plan_io import CheckedPlan


def main(socket, work):
    work = Path(work)
    build(work / "data", rows=60000, batch_rows=5000, deletes=3000)
    base = json.loads((work / "data/base.json").read_text())
    plan = CheckedPlan(base["plan"]["path"], base["plan"]["sha256"])
    vectors = np.fromfile(base["corpus"], "<f2").reshape(-1, 768)
    zeros = np.zeros(len(vectors), np.int32)
    for arm in ("e1", "dli_best"):
        result = {}
        for reuse in (False, True):
            out = work / f"{arm}-{reuse}"
            out.mkdir()
            cfg = dict(arm=arm, metric="cosine", set="test", threads=1, matched_cleanup=True, changing_panel=True,
                       last_batch=11, eval_batches=[5, 8, 11], query_start=0, query_end=6, grid=[500, 5000, 100000],
                       page_reuse=reuse)
            run_arm(cfg, plan, vectors, zeros, zeros, [dict(address=socket, port=5432)], "", psycopg.connect, out,
                    log=lambda *a, **k: None)
            with psycopg.connect(host=socket, user="task43", dbname="dpg_" + arm, autocommit=True) as db:
                db.execute("CHECKPOINT")
                census = db.execute("SELECT dli_research.temporal_page_census('temporal_idx')").fetchone()[0]
            with psycopg.connect(host=socket, user="task43", dbname="postgres", autocommit=True) as db:
                db.execute("DROP DATABASE dpg_" + arm)
            rows = [[json.loads(line)[k] for k in ("batch", "query", "budget", "ids", "scored_total")]
                    for line in (out / "rows.jsonl").open()]
            vacuums = sum(len(json.loads(line)["shards"][0]["vacuum"]) for line in (out / "batches.jsonl").open())
            result[reuse] = rows, census, vacuums
        same = result[False][0] == result[True][0]
        print(arm, "vacuum publications", result[True][2], "identical", same, "unreachable pages",
              [result[r][1]["unclassified_unreachable_pages"] for r in (False, True)], flush=True)
        if not same or (arm == "dli_best" and not result[True][2]):
            raise ValueError("answers differ, or no vacuum publication was exercised")


if __name__ == "__main__":
    main(*sys.argv[1:])
