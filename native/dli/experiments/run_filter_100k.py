"""Validation-only F-PG driver for checked 100K W1/W2 plans.

Run inside a fresh, caller-owned cluster. Source and binary manifests and
cluster lifecycle belong to the staging wrapper. This script never downloads
inputs, chooses knobs from observations, or retries a failed coverage gate.
"""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import psycopg

from native.dli.experiments.r3_validation import id_digest
from native.dli.experiments.task43_batch_apply import BatchApply
from native.dli.experiments.task43_filter_cohort import load_cohort
from native.dli.experiments.task43_pg_gold import pg_g1, shared_g1_agrees
from native.dli.experiments.task43_filtered_request import prepare_cap, request_cap, audit_cap_plan, audit_raw_coverage
from native.dli.experiments.task43_g1 import verified_filtered_recall
from native.dli.experiments.task43_plan_gate import require_plan
from native.dli.experiments.task43_plan_io import CheckedPlan
from native.dli.experiments.task43_plan_replay import PlanReplay
from native.dli.experiments.task43_temporal_batch import TemporalBatch
from native.dli.experiments.temporal_quality import literal, sha256, write

ARMS = ("e1", "dli_best", "hnsw", "ivfflat", "cli", "ccli")
FOUR = ("e1", "dli_best", "hnsw", "ivfflat")
INDEX = {"e1": "temporal_idx", "dli_best": "temporal_idx", "hnsw": "control_idx", "ivfflat": "control_idx",
         "cli": "cli_idx", "ccli": "cli_idx"}

_CLI_RUNTIME = None


class CliSingle:
    """F-PG CLI / C-CLI controller: the D-PG per-shard controller on one shard (built at batch 0, then maintained)."""

    def __init__(self, replay, db, vectors, payload_r, payload_rc, arm):
        from native.cli.trainer import Settings, configure_runtime
        from native.dli.experiments.task43_dpg import CliShard, ShardView
        global _CLI_RUNTIME
        if _CLI_RUNTIME is None:  # torch threads can be configured once per process
            _CLI_RUNTIME = configure_runtime(1)
        self.replay, self.view = replay, ShardView(0, 1)
        self.cli = CliShard(self.view, db, vectors, payload_r, payload_rc, arm, Settings())

    def advance(self):
        self.view.feed(self.replay.advance())
        return self.cli.advance()


def evaluation_window(config, batches):
    """Contiguous evaluated batches of a window job, or None to evaluate every replayed batch."""
    window = config.get("eval_batches")
    if window is None:
        return None
    if (not window or any(type(b) is not int for b in window) or window != list(range(window[0], window[-1] + 1))
            or window[0] < 0 or window[-1] >= batches):
        raise ValueError("evaluated batches must be a contiguous, in-range window")
    return window


def coverage_gated(arm, set_name):
    """Whether a highest-work coverage miss stops the run.

    Gated: arms whose highest knob is exhaustive (E1, DLI-best, IVFFlat) on the independent sets. HNSW is never
    exhaustive (amendment of 6 December 2026). On the descriptive correlated sets the fixed cap ceil(120/s) assumes
    matches independent of the query, so even an exhaustive scan can miss filtered neighbours; there coverage is
    measured and reported (amendment of 6 December 2026, after the rehearsal stop of 26347808 / 26347816).
    """
    return arm != "hnsw" and set_name.startswith("val_ind_")


def validate_config(config):
    arms = config.get("arms", FOUR)
    if not set(config["grids"]) <= set(ARMS) or not set(arms) <= set(config["grids"]):
        raise ValueError("an explicit grid is required for every arm run, and only for known arms")
    for arm, grid in config["grids"].items():
        if not grid or any(type(x) is not int or x <= 0 for x in grid) or grid != sorted(set(grid)):
            raise ValueError("grid must be strictly increasing positive integers")
    if config["grids"].get("hnsw", [0])[-1] > 1000:
        raise ValueError("pgvector HNSW ef_search exceeds 1000")
    if config.get("projection_only") is True:
        if config.get("timing_batches") != 2 or config.get("timing_queries") != 1:
            raise ValueError("projection segment is fixed to two batches and one validation query")
    if type(config["ivfflat_lists"]) is not int or not 1 <= config["ivfflat_lists"] <= 32768:
        raise ValueError("explicit IVFFlat build configuration required")
    # A rehearsal split into jobs (24 h rule) runs a subset of arms and workloads; each job replays the full stream.
    if not set(arms) <= set(ARMS) or not arms:
        raise ValueError("arms must be a non-empty subset of the F-PG arms")
    if not set(config.get("workloads", ("W1", "W2"))) <= {"W1", "W2"} or not config.get("workloads", ("W1", "W2")):
        raise ValueError("workloads must be a non-empty subset of W1, W2")


def run_plan(path, digest, workload, corpus, config, output):
    checked = CheckedPlan(path, digest)
    fixture = config.get("synthetic_fixture", False)
    if fixture and not (checked.plan.get("synthetic_fixture") is True and checked.plan["rows"] <= 10000 and len(checked.plan["batches"]) >= 3):
        raise ValueError("small synthetic fixture identity required")
    primary = config.get("primary") is True
    timing = config.get("timing_1m") is True  # 1M timing: validation "val" (s = 1), primary execution rules
    if primary and timing:
        raise ValueError("a run is either primary or 1M timing")
    execution = primary or timing  # primary execution: plan audit on query 0, no raw-coverage audit, exhaustive gate
    rows = 1000000 if execution else 100000
    if not fixture and (checked.plan["rows"] != rows or len(checked.plan["batches"]) != 21):
        raise ValueError("requires the complete 100K validation plan (rehearsal) or the 1M plan (primary)")
    scenario = {"W1": "insert_only", "W2": "constant_r"}[workload]
    if checked.plan["scenario"] != scenario:
        raise ValueError("plan workload identity mismatch")
    phase = "test" if primary else "val"
    panels = {phase + "_ind_" + s for s in ("1", "0.3", "0.1", "0.03", "0.01")}
    if workload == "W1":
        panels.update((phase + "_ind_0.003", phase + "_cor_0.1", phase + "_cor_0.01"))
    if fixture:
        panels = {"val_ind_0.3", "val_ind_0.01"}
    if timing:
        panels = {"val"}
    if config.get("sets"):
        # A rehearsal job may evaluate a subset of its workload's sets (24 h rule); every job replays the full stream.
        if not set(config["sets"]) <= panels:
            raise ValueError("requested sets are not registered for this workload")
        panels = set(config["sets"])
    if any(not panels.issubset(batch["sets"]) for batch in checked.plan["batches"]):
        raise ValueError("required validation panels missing")
    vectors = corpus[:checked.plan["rows"]]
    r, rc = checked.payload("r"), checked.payload("rc")
    with ExitStack() as stack:
        logs = {name: stack.enter_context((output / (name + ".jsonl")).open("x"))
                for name in ("batches", "rows", "plans", "coverage", "oracle", "runtime")}
        controllers, databases = {}, {}
        for arm in [a for a in ARMS if a in config.get("arms", FOUR)]:
            db = stack.enter_context(psycopg.connect(autocommit=True, prepare_threshold=None))
            databases[arm] = db
            schema = "fpg_" + workload.lower() + "_" + arm
            # CREATE SCHEMA refuses an existing fixture. Reusing an old heap
            # would invalidate publication history and build-time provenance.
            db.execute("CREATE SCHEMA " + schema)
            db.execute("SET search_path=" + schema + ",public")
            db.execute("SET jit=off")
            db.execute("SET max_parallel_workers_per_gather=0")
            db.execute("CREATE TABLE live(id int PRIMARY KEY,embedding halfvec(768) NOT NULL,payload_r int NOT NULL,payload_rc int NOT NULL)")
            replay = PlanReplay(checked, 1)
            if arm in ("e1", "dli_best"):
                flags = ",track_live=true" if arm == "dli_best" else ""
                db.execute("CREATE INDEX temporal_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops) WITH (temporal=true,recycle_postings=true" + flags + ")")
                db.execute("SET dli.temporal_consolidate=" + ("on" if arm == "dli_best" else "off"))
                controllers[arm] = TemporalBatch(replay, db, vectors, r, rc, arm, threads=4)
            elif arm in ("cli", "ccli"):
                controllers[arm] = CliSingle(replay, db, vectors, r, rc, arm)
            else:
                controllers[arm] = BatchApply(replay, [db], vectors, r, rc, arm)
            prepare_cap(db)
        batch_count = 2 if config.get("projection_only") else len(checked.plan["batches"])
        # Primary amendment of 7 December 2026 (b): a window job replays the prefix without evaluating it, evaluates
        # its batches, and stops after the last one.
        window = evaluation_window(config, len(checked.plan["batches"]))
        if window is not None:
            batch_count = window[-1] + 1
        for batch in range(batch_count):
            for arm, db in databases.items():
                batch_started = perf_counter()
                db.execute("SET dli.temporal_allocation=mdn_code")
                ledger = controllers[arm].advance()
                write(logs["batches"], {"workload": workload, "arm": arm, **ledger})
                if batch == 0 and arm in ("hnsw", "ivfflat"):
                    method = "hnsw" if arm == "hnsw" else "ivfflat"
                    opts = "" if arm == "hnsw" else " WITH (lists=" + str(config["ivfflat_lists"]) + ")"
                    db.execute("CREATE INDEX control_idx ON live USING " + method + "(embedding halfvec_cosine_ops)" + opts)
                if config.get("control_vacuum") and arm in ("hnsw", "ivfflat") and checked.plan["batches"][batch]["deletes"]:
                    # F-PG W2 control sensitivity (author's decision of 13 December 2026, option 2; descriptive only):
                    # the controls get the cleanup the learned controllers run after every batch with deletes.
                    vacuum_started = perf_counter()
                    db.execute("VACUUM (INDEX_CLEANUP ON) live")
                    write(logs["batches"], {"workload": workload, "arm": arm, "batch": batch, "control_vacuum_s":
                                            round(perf_counter() - vacuum_started, 1)})
                db.execute("ANALYZE live")
                live = {row[0] for row in db.execute("SELECT id FROM live")}
                expected = checked.plan["batches"][batch]
                if len(live) != expected["live_count"] or id_digest(live) != expected["live_sha256"]:
                    raise ValueError("arm heap differs from shared snapshot")
                db.execute("SET dli.temporal_allocation=" + ("proportional" if arm == "dli_best" else "mdn_code"))
                method = "dli" if arm in ("e1", "dli_best") else arm
                index = INDEX[arm]
                if window is not None and batch not in window:
                    write(logs["runtime"], {"batch": batch, "arm": arm, "replay_only": True,
                                            "wall_seconds": perf_counter() - batch_started})
                    continue
                for name in sorted(panels):
                    cohort = load_cohort(checked, batch, name, live, primary=primary, unfiltered_val=timing)
                    queries = cohort["queries"][:1] if config.get("projection_only") else cohort["queries"]
                    # Amendment of 7 December 2026: a query-range part evaluates test queries [start, end) only; the
                    # global query index is kept so parts merge per batch.
                    first_q = config.get("query_start", 0)
                    queries = queries[first_q:config.get("query_end", len(queries))]
                    if len(queries) == 0:
                        raise ValueError("empty query range")
                    for qi, vector in enumerate(queries, start=first_q):
                        q = literal(vector)
                        base = {"workload": workload, "arm": arm, "batch": batch, "set": name, "query": qi}
                        field, threshold, cap = cohort["field"], cohort["threshold"], cohort["cap"]
                        # Amendment of 6 December 2026: G1 in PostgreSQL's own stored representation (task43_pg_gold);
                        # agreement with the shared (Qdrant-representation) G1 is recorded, not enforced.
                        k_eff = cohort["gold"]["k_eff"]
                        exact, ties, plan = pg_g1(db, field, threshold, q, k_eff, record_plan=True)
                        agrees = shared_g1_agrees(exact, cohort["gold"]["ties"][qi], k_eff)
                        write(logs["oracle"], {**base, "ids": exact, "ties": ties, "plan": plan,
                                               "exact_agrees_shared_g1": agrees})
                        gate = coverage_gated(arm, "val_ind_1" if timing else name.replace("test_", "val_", 1))
                        if not execution:  # the rehearsal's raw-coverage gate
                            coverage = audit_raw_coverage(db, method, config["grids"][arm][-1], index, q, field,
                                                          threshold, cap, exact)
                            write(logs["coverage"], {**base, **coverage, "gate": gate})
                            if not coverage["pass"] and gate:
                                raise ValueError("registered high-work candidate coverage failed")
                        for knob in config["grids"][arm]:
                            # Primary amendment (a): the named-plan audit runs on the first query of each (batch, knob).
                            if not execution or qi == first_q:
                                named = audit_cap_plan(db, method, knob, index, q, field, threshold, cap)
                                write(logs["plans"], {**base, "budget": knob, "plan": named})
                            request_cap(db, 0, method, knob, q, field, threshold, cap)  # untimed warm-up
                            reply = request_cap(db, 0, method, knob, q, field, threshold, cap)
                            ids = [row[0] for row in reply.reply.rows]
                            recall = verified_filtered_recall(ids, ties, k_eff, live, cohort["payload"], threshold)
                            write(logs["rows"], {**base, "budget": knob, "ids": ids, **recall,
                                  "index_scored": reply.index_scored, "rerank_scored": reply.rerank_scored,
                                  "scored_total": reply.reply.scored, "raw_candidates": reply.raw_candidates,
                                  "server_ns": reply.reply.server_ns, "elapsed_ns": reply.reply.server_ns,
                                  "recall30_g1": recall["hits"], "k_eff": recall["k_eff"], "cap": cap})
                            # Primary known-answer gate (registered): G1 recall 1.0 at the exhaustive knob.
                            if execution and gate and knob == config["grids"][arm][-1] and recall["hits"] != k_eff:
                                raise ValueError("exhaustive known-answer gate failed")
                write(logs["runtime"], {"batch": batch, "arm": arm, "wall_seconds": perf_counter() - batch_started})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    validate_config(config)
    if sha256(Path(config["corpus"])) != config["corpus_sha256"]:
        raise ValueError("corpus hash mismatch")
    corpus = np.memmap(config["corpus"], dtype="<f2", mode="r").reshape(-1, 768)
    args.output.mkdir()
    try:
        for workload in [w for w in ("W1", "W2") if w in config.get("workloads", ("W1", "W2"))]:
            directory = args.output / workload
            directory.mkdir()
            plan = config["plans"][workload]
            run_plan(plan["path"], plan["sha256"], workload, corpus, config, directory)
    except Exception as exc:
        (args.output / "FAILED.json").write_text(json.dumps({"error": str(exc)}) + "\n")
        raise
    (args.output / "driver_complete.json").write_text(json.dumps({"complete": True, "independent_validation_pending": True, "projection_only": bool(config.get("projection_only"))}) + "\n")


if __name__ == "__main__":
    main()
