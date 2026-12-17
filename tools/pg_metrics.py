"""One window of the A9 metric follow-up, or one paired page-reuse run on one machine."""
import json
from pathlib import Path
import sys

import numpy as np
import psycopg

from pg_primary import PROBES, run
from pg_stream_pilot import CANDIDATES, HNSW, inputs
from native.dli.experiments.task43_dpg import run_arm

REUSE_GRID = [5000, 10000, 20000, 40000, 80000, 2000000]
REUSE_BATCHES = [5, 10, 15, 20]
DESIGN = dict(grid=REUSE_GRID, batches=REUSE_BATCHES, last=20)


def metrics(w, checked, vectors, socket, out):
    lo, hi = map(int, w["batches"].split(":"))
    q, r = map(int, w["queries"].split(":"))
    arm = w["arm"]
    metric = {"agnews-mxbai-1024-euclidean": "euclid", "llama-128-ip": "dot"}[w["dataset"]]
    run(dict(arm=arm, metric=metric, ivf_build_mem=None, set=w["panel"], threads=4, matched_cleanup=True,
             changing_panel=True, last_batch=hi - 1, eval_batches=list(range(lo, hi)), query_start=q, query_end=r,
             ivfflat_lists=10000, grid=HNSW if arm == "hnsw" else PROBES if arm == "slmi4" else CANDIDATES),
        checked, vectors, socket, out)


def reuse(w, checked, vectors, socket, out, design=DESIGN):
    """The same replay twice on this server: page reuse off and on. One thread, so that training repeats."""
    zeros = np.zeros(len(vectors), np.int32)
    q, r = map(int, w["queries"].split(":"))
    for setting in w["order"].split("-"):
        a = out / setting
        a.mkdir()
        cfg = dict(arm=w["arm"], metric="cosine", set=w["panel"], threads=1, matched_cleanup=True, changing_panel=True,
                   last_batch=design["last"], eval_batches=design["batches"], query_start=q, query_end=r,
                   grid=design["grid"],
                   page_reuse=setting == "on")
        (out / f"config-{setting}.json").write_text(json.dumps(cfg))
        gates = run_arm(cfg, checked, vectors, zeros, zeros, [dict(address=socket, port=5432)], "", psycopg.connect, a)
        batches, grid = len(design["batches"]), len(design["grid"])
        n = batches * (r - q)
        if gates != dict(membership=design["last"] + 1, global_oracle_independent=n, exhaustive_global=n, exhaustive_shard=n,
                         named_plans=batches * grid, accounting=n * grid):
            raise ValueError(gates)
        name = "dpg_" + w["arm"]
        with psycopg.connect(host=socket, user="task43", dbname=name, autocommit=True) as db:
            db.execute("CHECKPOINT")
            options = db.execute("SELECT reloptions FROM pg_class WHERE relname='temporal_idx'").fetchone()[0]
            if ("recycle_drained_buffer=true" in options) != (setting == "on"):
                raise ValueError("wrong page-reuse setting")
            census = db.execute("SELECT dli_research.temporal_page_census('temporal_idx')").fetchone()[0]
            size = db.execute("SELECT pg_relation_size('temporal_idx')").fetchone()[0]
        (a / "census.json").write_text(json.dumps(dict(options=options, census=census, index_bytes=size)))
        with psycopg.connect(host=socket, user="task43", dbname="postgres", autocommit=True) as db:
            db.execute("DROP DATABASE " + name)
            db.execute("CHECKPOINT")
        (a / "gates.json").write_text(json.dumps(dict(arm=w["arm"], S=1, counts=gates, **{"pass": True})))
    (out / "driver_complete.json").write_text(json.dumps(dict(complete=True)))


def fixture(socket, out, metrics):
    """Synthetic gate: every arm, metric and delete setting, then one paired reuse run. No real data."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from native.dli.experiments.make_dpg_main_fixture import build
    from native.dli.experiments.task43_plan_io import CheckedPlan
    from tests.metric_fixture import main as check
    for metric in metrics:
        for arm in ("e1", "dli_best", "slmi4", "hnsw"):
            for deletes in (0, 300):
                check(socket, out, arm, metric, deletes)
    build(out / "reuse-data", rows=60000, batch_rows=5000, deletes=0)
    base = json.loads((out / "reuse-data/base.json").read_text())
    checked = CheckedPlan(base["plan"]["path"], base["plan"]["sha256"])
    vectors = np.fromfile(base["corpus"], "<f2").reshape(-1, 768)
    for arm in ("e1", "dli_best"):
        (out / arm).mkdir()
        reuse(dict(arm=arm, queries="0:6", order="off-on", panel="test"), checked, vectors, socket, out / arm,
              dict(grid=[500, 100000], batches=[6, 11], last=11))
        rows, census = {}, {}
        for setting in ("off", "on"):
            rows[setting] = [[json.loads(line)[k] for k in ("batch", "query", "budget", "ids", "scored_total")]
                             for line in (out / arm / setting / "rows.jsonl").open()]
            census[setting] = json.loads((out / arm / setting / "census.json").read_text())
        print("reuse", arm, "answers and work identical:", rows["off"] == rows["on"],
              {k: (v["index_bytes"], v["census"]["unclassified_unreachable_pages"]) for k, v in census.items()}, flush=True)
        if rows["off"] != rows["on"]:
            raise ValueError("page reuse changed answers or work")
    if len(metrics) > 1:  # the sealed build cannot reuse pages after a vacuum publication
        from tests.reuse_delete_fixture import main as deletes_check
        (out / "reuse-deletes").mkdir()
        deletes_check(socket, out / "reuse-deletes")
    for path in out.rglob("corpus.f16"):
        path.unlink()
    (out / "driver_complete.json").write_text(json.dumps(dict(complete=True)))


def main(root, window, socket, out):
    if window in ("fixture", "fixture-cosine"):  # the sealed build supports cosine only
        return fixture(socket, out, ("cosine",) if window == "fixture-cosine" else ("cosine", "euclid", "dot"))
    w, = [j for j in json.loads(Path("/inputs/windows.json").read_text()) if j["id"] == window]
    checked, vectors, _ = inputs(root, w["dataset"] + "-" + w["workload"], w["arm"], primary=True)
    if checked.plan["seed"] != w["seed"] or len(checked.plan["batches"]) != 21:
        raise ValueError("window differs from plan")
    {"a9m": metrics, "reuse": reuse}[w["study"]](w, checked, vectors, socket, out)


if __name__ == "__main__":
    output = Path(sys.argv[4])
    try:
        main(Path(sys.argv[1]), sys.argv[2], sys.argv[3], output)
    except Exception as exc:
        (output / "FAILED.json").write_text(json.dumps({"error": repr(exc)}))
        raise
