"""Validation-only Phase 3 replay of E1 and the native DLI-best composition."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path

import numpy as np
import psycopg

from native.dli.experiments.dli_best_allocation import compare_native
from native.dli.experiments.r3_validation import (
    DIM, KNOWN_QUERY, LATE_BUDGETS, PANELS, configure, load_plan, mutate,
)
from native.dli.experiments.r3_primary_spec import WINDOWS
from native.dli.experiments.run_native300k import INDEX, QUERY, scan_names
from native.dli.experiments.temporal_quality import literal, traced, write

ARMS = ("e1", "best")
GRID = (*LATE_BUDGETS, 2_000_000)
EXACT = """SELECT id, embedding <=> %s::halfvec AS distance
           FROM live ORDER BY distance, id LIMIT 31"""


def check_plan(db, stmt, params, exact):
    plan = db.execute("EXPLAIN (FORMAT JSON) " + stmt, params).fetchone()[0]
    if scan_names(plan) != ({("Seq Scan", None)} if exact else {("Index Scan", INDEX)}):
        raise ValueError(f"unexpected query plan: {plan}")
    return plan


def cohort(root, batch, panel):
    entry = batch["sets"][panel]
    queries = np.fromfile(root / entry["queries"], "<f4").reshape(-1, DIM)
    source_gold = np.fromfile(root / entry["gold"], "<u8").reshape(-1, 30)
    if len(queries) != 32 or len(source_gold) != 32 or entry["n"] != 32:
        raise ValueError("pilot expects the frozen validation cohort")
    for i, (query, gold) in enumerate(zip(queries, source_gold, strict=True)):
        yield i, literal(query), gold.tolist()


def capture(db, args, batch, arm, ids, census, panel, out):
    for i, q, source_gold in cohort(args.plan, batch, panel):
        base = {"arm": arm, "batch": batch["index"], "panel": panel, "query": i}
        with db.transaction():
            configure(db, exact=True)
            if i == 0:
                write(out["plans"], {**base, "budget": "exact", "plan": check_plan(db, EXACT, (q,), True)})
            exact = db.execute(EXACT, (q,)).fetchall()
        if len(exact) != 31 or len({row[0] for row in exact}) != 31:
            raise ValueError("incomplete or duplicate exact reference")
        gold = [row[0] for row in exact[:30]]
        write(out["gold"], {**base, "ids": gold, "boundary_tie": exact[29][1] == exact[30][1],
                            "boundary_distance": [exact[29][1], exact[30][1]], "source_ids": source_gold})
        first_inputs = None
        for budget in GRID:
            stmt = KNOWN_QUERY if budget == GRID[-1] else QUERY
            with db.transaction():
                configure(db)
                db.execute("SET LOCAL enable_sort=off")
                db.execute("SELECT set_config('dli.temporal_budget',%s,true)", (str(budget),))
                if i == 0:
                    write(out["plans"], {**base, "budget": budget, "plan": check_plan(db, stmt, (q,), False)})
                if arm == "best":
                    result, work, inputs = compare_native(db, stmt, (q,), budget, census)
                    if first_inputs is None:
                        first_inputs = inputs
                        write(out["inputs"], {**base, "inputs": inputs})
                    elif inputs != first_inputs:
                        raise ValueError("routing inputs changed within a frozen snapshot")
                else:
                    result, (slots, scored, _) = traced(db, stmt, (q,))
                    work = {"scored": scored, "slots": slots}
            returned, = result
            if len(returned) != len(set(returned)) or not set(returned) <= ids:
                raise ValueError("DLI produced invalid returned IDs")
            if budget == GRID[-1] and (len(returned) != 30 or work["scored"] != len(ids)):
                raise ValueError("known-answer work is not exhaustive")
            write(out["rows"], {**base, "budget": budget, "ids": returned, **work})


def posting_count(census):
    """Count non-tombstoned postings, including the insertion buffer."""
    return census["buffer_live"] + sum(
        bucket["live"] for level in census["levels"] for bucket in level["buckets"]
    )


def reconcile_delete_cleanup(db, expected, meta, out):
    """Verify the isolated pilot's ordinary VACUUM before rebuilding or scoring.

    VACUUM can skip pruning a pinned heap page. The index AM only prunes
    TIDs that PostgreSQL declares removable, so it can retain such rows
    correctly. Retry once before changing the index generation. A quiet
    lab still requires exact posting/heap count parity to admit timings.
    """
    sql = "SELECT dli_research.temporal_bucket_census('temporal_idx')"
    first = posting_count(db.execute(sql).fetchone()[0])
    observed = first
    reports = []
    retried = first > expected
    if retried:
        def notice(diag):
            if diag.severity_nonlocalized in ("INFO", "WARNING"):
                reports.append({"message": diag.message_primary, "detail": diag.message_detail})

        db.add_notice_handler(notice)
        try:
            db.execute("VACUUM (INDEX_CLEANUP ON, VERBOSE) live")
        finally:
            db.remove_notice_handler(notice)
        observed = posting_count(db.execute(sql).fetchone()[0])
    write(out, {**meta, "heap_live": expected, "postings_after_first_vacuum": first,
                "postings_after_cleanup": observed, "vacuum_retried": retried,
                "vacuum_reports": reports})
    if observed != expected:
        raise ValueError(f"post-VACUUM posting/heap mismatch at {meta}: {observed} != {expected}")


def run(db, args, plan, snapshots, out):
    for ddl in ("CREATE EXTENSION vector", "CREATE EXTENSION lmi", "CREATE EXTENSION dli",
                "SET jit=off", "SET max_parallel_workers_per_gather=0"):
        db.execute(ddl)
    for arm in ARMS:
        db.execute(f"CREATE SCHEMA pilot_{arm}")
        db.execute(f"SET search_path=pilot_{arm},public")
        db.execute("CREATE TABLE live(id int PRIMARY KEY, embedding halfvec(768) NOT NULL)")
        flags = "temporal=true,recycle_postings=true"
        if arm == "best":
            flags += ",track_live=true"
        db.execute(f"""CREATE INDEX temporal_idx ON live
                   USING dli(embedding dli_research.dli_halfvec_cosine_ops) WITH ({flags})""")
        db.execute("SELECT set_config('dli.temporal_consolidate', %s, false)", ("on" if arm == "best" else "off",))
        db.execute("SET dli.temporal_allocation=mdn_code")
        iteration = 0
        for batch in plan["batches"][:snapshots]:
            meta = {"arm": arm, "batch": batch["index"]}
            iteration, ids, events = mutate(db, args.plan, batch, args.corpus_map, "e1",
                                            iteration, 4, out[f"publications-{arm}"])
            if any(not row["published"] for row in events):
                raise ValueError("buffer publication was not recorded")
            if plan["scenario"] == "constant_r" and batch["deletes"]:
                reconcile_delete_cleanup(db, len(ids), meta, out["cleanup"])
            if arm == "best" and batch["deletes"]:
                while True:
                    event = db.execute("SELECT dli_research.vacuum_temporal('temporal_idx')").fetchone()[0]
                    if not event["published"]:
                        break
                    write(out["vacuum"], {**meta, "event": event})
            census = db.execute("SELECT dli_research.temporal_bucket_census('temporal_idx')").fetchone()[0]
            write(out["snapshots"], {**meta, "live_count": len(ids), "live_sha256": batch["live_sha256"],
                                     "index_bytes": db.execute("SELECT pg_relation_size('temporal_idx')").fetchone()[0],
                                     "census": census})
            db.execute("ANALYZE live")
            db.execute("SET dli.temporal_allocation=" + ("proportional" if arm == "best" else "mdn_code"))
            for panel in PANELS[plan["scenario"]]:
                capture(db, args, batch, arm, ids, census, panel, out)
            db.execute("SET dli.temporal_allocation=mdn_code")
            print(meta, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--rehearsal", action="store_true")
    args = parser.parse_args()
    if not Path(os.environ.get("PGHOST", "")).is_absolute():
        parser.error("a private PostgreSQL socket is required")
    plan = load_plan(args.plan, args.reference)
    batches = WINDOWS[plan["scenario"]][-1][-1] + 1
    if len(plan["batches"]) != batches or plan["seed"] != 20261121 or plan["rows"] != 1_000_000:
        parser.error("plan differs from the frozen Phase 3 input")
    args.corpus_map = np.memmap(args.corpus, dtype="<f2", mode="r").reshape(-1, DIM)
    args.out.mkdir()
    snapshots = 1 if args.rehearsal else batches
    scope = {"scenario": plan["scenario"], "rehearsal": args.rehearsal, "snapshots": snapshots}
    if plan["scenario"] == "constant_r":
        scope["delete_cleanup"] = "audited_one_retry"
    (args.out / "scope.json").write_text(json.dumps(scope) + "\n")
    with psycopg.connect(autocommit=True, prepare_threshold=None) as db, ExitStack() as files:
        out = {name: files.enter_context((args.out / f"{name}.jsonl").open("x"))
               for name in ("rows", "plans", "gold", "inputs", "snapshots", "vacuum", "cleanup",
                            "publications-e1", "publications-best")}
        run(db, args, plan, snapshots, out)
    (args.out / "COMPLETE").write_text("Validation-only replay completed\n")


if __name__ == "__main__":
    main()
