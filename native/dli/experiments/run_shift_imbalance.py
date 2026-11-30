"""Run the independent Shift policy study in a disposable PostgreSQL instance."""
import argparse
from bisect import bisect_right
from collections import defaultdict
from contextlib import ExitStack
import json
import os
from pathlib import Path
from types import SimpleNamespace
import time

import numpy as np
import psycopg

from native.dli.experiments.imbalance_trigger import publication_decision
from native.dli.experiments.r3_validation import DIM, capture, copy_rows, id_digest, load_plan
from native.dli.experiments.run_native300k import compact
from native.dli.experiments.temporal_quality import sha256, write

ARMS = ("e1", "e1r", "trigger")
WINDOWS = ((0, 2), (3, 5), (6, 8), (9, 11), (12, 14), (15, 17), (18, 19))


class TriggerCapture:
    """Relabel benchmark rows while letting the existing E1 capture check its plan."""

    def __init__(self, stream):
        self.stream = stream

    def write(self, line):
        row = json.loads(line)
        row["arm"] = "trigger"
        self.stream.write(json.dumps(row, allow_nan=False) + "\n")

    def flush(self):
        self.stream.flush()


def publish_ready(db, arm, iteration, threads, publications, decisions):
    decision = None
    if arm == "trigger":
        started = time.perf_counter()
        census = db.execute("SELECT dli_research.temporal_bucket_census('temporal_idx')").fetchone()[0]
        decision = publication_decision(census)
        decision["census_and_decision_s"] = time.perf_counter() - started
    retrain = decision["retrain"] if decision else arm == "e1r"
    event = compact(db, publications, iteration, retrain, threads, export_mode="sample")
    if not event["published"]:
        raise ValueError("full buffer failed to publish")
    if decision is not None:
        expected_reuse = decision["occupied"] and not retrain
        if (event["generation"] != decision["generation"] + 1 or
                event["target_level"] != decision["target_level"] or event["model_reused"] != expected_reuse):
            raise ValueError("native target or reuse disagrees with recorded trigger decision")
        write(decisions, {**decision, "iteration":iteration, "published_generation":event["generation"],
                          "model_reused":event["model_reused"]})


def run_arm(db, arm, plan, root, corpus, out, window=None):
    db.execute(f"CREATE SCHEMA study_{arm}")
    db.execute(f"SET search_path=study_{arm},public")
    db.execute("CREATE TABLE live(id int PRIMARY KEY, embedding halfvec(768) NOT NULL)")
    db.execute("""CREATE INDEX temporal_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops)
                 WITH (temporal=true, recycle_postings=true)""")
    capture_args = SimpleNamespace(scenario="shift", source_rows=plan["rows"], late_timing=False,
                                   primary_window=(0,19), primary_panel="mq", plan=root)
    streams = {k:TriggerCapture(out[k]) for k in ("plans","known","gates","rows")} if arm == "trigger" else out
    iteration = buffered = 0
    first, last = window or (0, len(plan["batches"]) - 1)
    for batch in plan["batches"][:last + 1]:
        started = time.perf_counter()
        batch_index = batch["index"]
        inserts = np.fromfile(root / f"batch_{batch_index:02d}" / "insert.u32", "<u4")
        if (batch["deletes"] or len(inserts) != batch["inserts"] or
                (len(inserts) and (inserts.min() < 1 or inserts.max() > len(corpus)))):
            raise ValueError("mutation payload differs from the Shift plan")
        offset = 0
        while offset < len(inserts):
            count = min(5000-buffered, len(inserts)-offset)
            copy_rows(db, corpus, inserts[offset:offset+count])
            buffered += count
            offset += count
            if buffered == 5000:
                iteration += 1
                publish_ready(db, arm, iteration, 4, out[f"publications-{arm}"], out["decisions"])
                buffered = 0
        live = {r[0] for r in db.execute("SELECT id FROM live")}
        digest = id_digest(live)
        if len(live) != batch["live_count"] or digest != batch["live_sha256"]:
            raise ValueError(f"live-set ledger mismatch at {arm}/{batch_index}")
        write(out["batches"], {"arm":arm, "batch":batch_index, "live_count":len(live),
                              "live_sha256":digest, "maintenance_and_build_s":time.perf_counter()-started})
        # The frozen helper uses the distinct arm name to label rows. The
        # trigger serves through the same E1 plan name and effort grid.
        if batch_index >= first:
            capture(db, capture_args, batch, "e1" if arm == "trigger" else arm, corpus, live, streams)
        print(f"{arm} batch={batch_index} live={len(live)} publications={iteration}", flush=True)


def verify_query_cohorts(root, plan, corpus):
    # The pinned planner samples ordered, unique held-out row IDs, writes
    # the first 1000 to MQ and the remaining 32 to MQ validation. Match
    # the recovered vector sequence to increasing held-out source IDs.
    panel_specs = plan["batches"][0]["sets"]
    holdout = np.fromfile(root / "holdout_rows.u32", "<u4")
    locations = defaultdict(list)
    for index, vector in zip(holdout, corpus[holdout], strict=True):
        locations[vector.tobytes()].append(int(index))
    previous = -1
    for panel in ("mq", "mq_val"):
        spec = panel_specs[panel]
        if any(batch["sets"][panel]["queries"] != spec["queries"] for batch in plan["batches"]):
            raise ValueError("MQ query payload changed across snapshots")
        vectors = np.fromfile(root / spec["queries"], "<f4").reshape(-1, DIM)
        if len(vectors) != spec["n"] or not np.array_equal(vectors, vectors.astype("<f2").astype("<f4")):
            raise ValueError("MQ inputs did not originate from stored halfvec values")
        for vector in vectors.astype("<f2"):
            ids = locations[vector.tobytes()]
            next_id = bisect_right(ids, previous)
            if next_id == len(ids):
                raise ValueError("MQ query panels do not match ordered distinct held-out IDs")
            previous = ids[next_id]
    for batch in plan["batches"]:
        inserts = np.fromfile(root / f"batch_{batch['index']:02d}" / "insert.u32", "<u4")
        if np.intersect1d(inserts.astype(np.int64)-1, holdout).size:
            raise ValueError("held-out query source row also appears in the write stream")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("plan", "corpus", "inputs", "out"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--window", type=int, nargs=2)
    parser.add_argument("--fixture", action="store_true", help="explicitly label a reduced local rehearsal")
    args = parser.parse_args()
    if not Path(os.environ.get("PGHOST","")).is_absolute():
        parser.error("a private PostgreSQL socket is required")
    expected = {}
    for line in args.inputs.read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        expected[name] = digest
    if sha256(args.corpus) != expected["corpus.f16le"] or sha256(args.plan/"plan.json") != expected["plan/plan.json"]:
        raise ValueError("fresh corpus or plan does not match the pinned input manifest")
    plan = load_plan(args.plan, None)
    count = len(plan["batches"])
    window = tuple(args.window) if args.window else (0, count - 1)
    if plan["scenario"] != "shift" or plan["seed"] != 20261127:
        raise ValueError("wrong Shift scenario or seed")
    if args.fixture:
        if plan["rows"] > 60_000 or not 0 <= window[0] <= window[1] < count:
            raise ValueError("invalid reduced rehearsal scope")
    elif (plan["rows"] != 1_000_000 or [b["index"] for b in plan["batches"]] != list(range(20))
          or window not in WINDOWS or any((b["sets"]["mq"]["n"],b["sets"]["mq_val"]["n"]) != (1000,32)
                                          for b in plan["batches"])):
        raise ValueError("plan or window is outside the preregistered Shift scope")
    corpus = np.memmap(args.corpus, dtype="<f2", mode="r").reshape(plan["rows"], DIM)
    verify_query_cohorts(args.plan, plan, corpus)
    args.out.mkdir()
    with ExitStack() as stack:
        db = stack.enter_context(psycopg.connect(autocommit=True, prepare_threshold=None))
        names = ("batches","plans","known","gates","rows","decisions",*(f"publications-{a}" for a in ARMS))
        out = {name:stack.enter_context((args.out/f"{name}.jsonl").open("x")) for name in names}
        for sql in ("CREATE EXTENSION vector", "CREATE EXTENSION lmi VERSION '0.4'", "CREATE EXTENSION dli",
                    "SET jit=off", "SET max_parallel_workers_per_gather=0"):
            db.execute(sql)
        for arm in ARMS:
            run_arm(db, arm, plan, args.plan, corpus, out, window)
    (args.out / "scope.json").write_text(json.dumps({"window":window, "fixture":args.fixture}) + "\n")
    (args.out/"COMPLETE").write_text("Shift policy replay complete; independent validation pending\n")


if __name__ == "__main__":
    main()
