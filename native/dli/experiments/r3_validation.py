"""R3 pilot and frozen-window replay on an isolated PostgreSQL runtime.

The planner's row order and live-set digests govern ingestion. Each arm gets
its own schema and heap. Exact SQL, timed index scans and DLI work traces use
the same stored halfvec operator, with independent plan gold for recall.
"""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import random
import struct
import time

import numpy as np
import psycopg

from native.dli.experiments.r3_primary_spec import panel_pair, validate_scope
from native.dli.experiments.run_native300k import FULL, INDEX, QUERY, compact, scan_names
from native.dli.experiments.temporal_quality import MEASURE_FUNCTION, literal, sha256, traced, write

# The shared gold breaks exact score ties by smaller ID. Apply the same
# secondary key only to untimed known-answer queries. Timed ANN stays unchanged.
KNOWN_QUERY = ("SELECT ARRAY(SELECT id FROM live "
               "ORDER BY embedding <=> %s::halfvec, id LIMIT 30)")

BUDGETS = (1000, 2000, 3500, 5000, 7000, 10000, 14000, 20000, 28000, 40000, 50000, 56000, 80000)
LATE_BUDGETS = (*BUDGETS, 113000, 160000, 226000, 320000)
CONTROLS = {"ivfflat": ("ivfflat.probes", (1, 2, 4, 8, 16, 32, 64)),
            "hnsw": ("hnsw.ef_search", (40, 80, 120, 200, 400)),
            "hnsw_m4": ("hnsw.ef_search", (30, 40, 60, 80, 120, 200, 400, 800, 1000))}
PANELS = {"shift": ("mq_val", "ids_val", "ood_val"), "insert_only": ("val",), "constant_r": ("val",)}
INDEXES = {"e1": INDEX, "e1r": INDEX, "ivfflat": "ivf_idx", "hnsw": "hnsw_idx", "hnsw_m4": "hnsw_idx"}
DIM = 768


def ivf_lists(rows):
    # The local delete fixture begins with only 6,000 live vectors. A
    # 100-list build can return fewer than 30 even before the first delete.
    return 16 if rows < 1_000_000 else 100


def effort_grid(arm, rows, *, primary=False):
    if arm not in CONTROLS:
        return "dli.temporal_budget", (LATE_BUDGETS if primary else BUDGETS)
    name, sizes = CONTROLS[arm]
    if arm == "ivfflat":
        sizes = tuple(size for size in sizes if size < ivf_lists(rows))
    if primary and arm == "hnsw":
        sizes = (30, *sizes)
    return name, sizes


def load_plan(directory, reference):
    plan = json.loads((directory / "plan.json").read_text())
    if reference:
        expected = json.loads(reference.read_text())
        for key in ("scenario", "rows", "seed", "batches", "meta", "gold_rule", "files"):
            if plan[key] != expected[key]:
                raise ValueError(f"regenerated plan differs in {key}")
    for name, digest in plan["files"].items():
        path = Path(name)
        if path.is_absolute() or ".." in path.parts or sha256(directory / path) != digest:
            raise ValueError(f"invalid plan payload {name}")
    return plan


def id_digest(ids):
    return hashlib.sha256(np.asarray(sorted(ids), dtype="<u4").tobytes()).hexdigest()


def first_crossing(recalls, costs, target=0.90):
    """Interpolate at the first upward crossing, without extrapolation."""
    if recalls[0] > target:
        return None, "below_range"
    if recalls[0] == target:
        return float(costs[0]), "ok"
    for i in range(1, len(recalls)):
        if recalls[i] >= target:
            t = (target - recalls[i-1]) / (recalls[i] - recalls[i-1])
            return float(costs[i-1] + t * (costs[i] - costs[i-1])), "ok"
    return None, "not_reached"


def paired_batch_difference(a, b, seed=20261121, resamples=10000):
    """Equal batch weights with joint per-batch query draws across both arms."""
    if len(a) != len(b) or not len(a):
        raise ValueError("unpaired batches")
    rng = np.random.default_rng(seed)
    points, boot = [], np.zeros(resamples)
    for left, right in zip(a, b):
        left, right = np.asarray(left), np.asarray(right)
        if left.ndim != 1 or left.shape != right.shape or not len(left):
            raise ValueError("unpaired queries")
        delta = left - right
        points.append(delta.mean())
        boot += delta[rng.integers(0, len(delta), size=(resamples, len(delta)))].mean(1)
    return float(np.mean(points)), np.percentile(boot / len(points), [2.5, 97.5]).tolist()


def copy_rows(db, corpus, ids):
    """Binary COPY preserves source IDs, stored precision and insert order."""
    dtype = np.dtype([("fields", ">i2"), ("id_bytes", ">i4"), ("id", ">i4"),
                      ("embedding_bytes", ">i4"), ("dim", ">i2"), ("reserved", ">i2"),
                      ("vector", ">f2", (DIM,))])
    with db.cursor() as cursor, cursor.copy("COPY live FROM STDIN (FORMAT binary)") as stream:
        stream.write(b"PGCOPY\n\xff\r\n\0" + struct.pack(">ii", 0, 0))
        for start in range(0, len(ids), 5000):
            group = ids[start:start+5000]
            vectors = corpus[group.astype(np.int64)-1]
            if not np.isfinite(vectors).all() or not np.any(vectors != 0, axis=1).all():
                raise ValueError("invalid cosine input")
            rows = np.zeros(len(group), dtype=dtype)
            rows["fields"], rows["id_bytes"], rows["id"] = 2, 4, group
            rows["embedding_bytes"], rows["dim"], rows["vector"] = 4 + 2*DIM, DIM, vectors
            stream.write(rows.tobytes())
        stream.write(struct.pack(">h", -1))


def mutate(db, root, batch, corpus, arm, iteration, threads, out):
    directory = root / f"batch_{batch['index']:02d}"
    inserts, deletes = (np.fromfile(directory / name, "<u4")
                        for name in ("insert.u32", "delete.u32"))
    if (len(inserts), len(deletes)) != (batch["inserts"], batch["deletes"]):
        raise ValueError("mutation payload count mismatch")
    if any(len(ids) and (ids.min() < 1 or ids.max() > len(corpus)) for ids in (inserts, deletes)):
        raise ValueError("out-of-range mutation ID")
    start, publication = 0, []
    temporal = arm in ("e1", "e1r")
    status_sql = "SELECT dli_research.temporal_status('temporal_idx')"
    while start < len(inserts):
        if temporal:
            status = db.execute(status_sql).fetchone()[0]
            space = status["buffer_capacity"] - status["buffer_entries"]
            if space <= 0:
                raise RuntimeError("buffer was left ready after publication")
        else:
            space = len(inserts)
        group = inserts[start:start+space]
        copy_rows(db, corpus, group)
        start += len(group)
        if temporal and len(group) == space:
            iteration += 1
            event = compact(db, out, iteration, arm == "e1r", threads, export_mode="sample")
            if not event["published"]:
                raise RuntimeError("full buffer did not publish")
            publication.append(event)
    if len(deletes):
        count = db.execute("DELETE FROM live WHERE id = ANY(%s)", (deletes.tolist(),)).rowcount
        if count != len(deletes):
            raise ValueError("delete references a non-live point")
        # Pilot policy: remove dead postings before the next scheduled drain.
        db.execute("VACUUM (INDEX_CLEANUP ON) live")
    ids = {row[0] for row in db.execute("SELECT id FROM live")}
    if len(ids) != batch["live_count"] or id_digest(ids) != batch["live_sha256"]:
        raise ValueError("live-set ledger mismatch")
    return iteration, ids, publication


def reconcile_constant_r_cleanup(db, expected, meta, stream):
    """Audit physical postings after VACUUM and retry one ordinary cleanup.

    A pinned heap page may postpone pruning; the AM must not remove tuples
    unless VACUUM says they are removable. Never admit a count mismatch.
    """
    def count():
        census = db.execute("SELECT dli_research.temporal_bucket_census('temporal_idx')").fetchone()[0]
        return census["buffer_live"] + sum(bucket["live"] for level in census["levels"] for bucket in level["buckets"])

    first = count()
    retried = first > expected
    started = time.perf_counter()
    if retried:
        db.execute("VACUUM (INDEX_CLEANUP ON) live")
    elapsed = time.perf_counter() - started if retried else 0.0
    final = count() if retried else first
    write(stream, {**meta, "heap_live": expected, "postings_after_first_vacuum": first,
                   "postings_after_cleanup": final, "vacuum_retried": retried,
                   "retry_seconds": elapsed})
    if final != expected:
        raise ValueError(f"post-VACUUM posting/heap mismatch at {meta}: {final} != {expected}")


def configure(db, exact=False):
    db.execute("SET LOCAL enable_seqscan=" + ("on" if exact else "off"))
    db.execute("SET LOCAL enable_indexscan=" + ("off" if exact else "on"))
    db.execute("SET LOCAL enable_indexonlyscan=off")
    db.execute("SET LOCAL enable_bitmapscan=off")


def checked_ids(ids, live):
    if len(ids) != 30 or len(set(ids)) != 30 or not set(ids) <= live:
        raise ValueError(f"invalid top-30: returned {len(ids)}, unique {len(set(ids))}, "
                         f"non-live {len(set(ids) - live)}")


def recall(actual, gold):
    return len(set(actual).intersection(gold)) / 30


def tie_flags(corpus, ids, queries):
    """Identify exact Float64 score ties at ranks 30 and 31 for a panel."""
    ref = corpus[np.asarray(sorted(ids), dtype=np.int64)-1].astype(np.float64)
    ref /= np.linalg.norm(ref, axis=1, keepdims=True)
    q = queries.astype(np.float64)
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    # Bound score and partition workspace for the 1,000-query panel.
    flags = []
    for offset in range(0, len(q), 32):
        top = np.partition(q[offset:offset+32] @ ref.T, -31, axis=1)[:, -31:]
        smallest = np.partition(top, 1, axis=1)[:, :2]
        flags.extend(smallest[:, 0] == smallest[:, 1])
    return flags


def capture_bucket_census(db, ids, ownership):
    census = db.execute("SELECT dli_research.temporal_bucket_census('temporal_idx')").fetchone()[0]
    if census["generation"] != ownership["generation"]:
        raise ValueError("bucket and ownership censuses used different generations")
    population = census["buffer_live"]
    for level in census["levels"]:
        live = [b["live"] for b in level["buckets"]]
        if not live or not sum(live):
            raise ValueError("empty learned level in Shift bucket census")
        level["max_over_mean"] = max(live) * len(live) / sum(live)
        population += sum(live)
    if population != len(ids):
        raise ValueError("Shift bucket census disagrees with heap live population")
    return census


def trace_buckets(db, q, census):
    notices = []
    prefix = "Temporal DLI buckets: generation="

    def collect(diagnostic):
        message = diagnostic.message_primary or ""
        if message.startswith(prefix):
            gen, _, payload = message[len(prefix):].partition(" ")
            notices.append((int(gen), json.loads(payload)))

    db.add_notice_handler(collect)
    try:
        db.execute("SET LOCAL dli.temporal_trace_buckets=on")
        result, accounting = traced(db, QUERY, (q,))
        db.execute("SET LOCAL dli.temporal_trace_buckets=off")
    finally:
        db.remove_notice_handler(collect)
    if len(notices) != 1 or notices[0][0] != census["generation"]:
        raise ValueError("missing bucket purchases for the current generation")
    selected = notices[0][1]
    counts = {(level["level"], b["bucket"]): (b["slots"], b["live"])
              for level in census["levels"] for b in level["buckets"]}
    counts[0, 0] = census["buffer_slots"], census["buffer_live"]
    seen = set()
    slots = scored = 0
    for level, bucket, count in selected:
        key = (level, bucket)
        if key in seen or key not in counts or counts[key][0] != count or count <= 0:
            raise ValueError("invalid purchased bucket")
        seen.add(key)
        slots += count
        scored += counts[key][1]
    if [slots, scored] != list(accounting[:2]):
        raise ValueError("purchased buckets disagree with scan accounting")
    return result, accounting, selected


def capture(db, args, batch, arm, corpus, live, out, bucket_census=None):
    temporal = arm in ("e1", "e1r")
    setting, grid = effort_grid(arm, args.source_rows, primary=bool(args.primary_window))
    if args.late_timing:
        grid = LATE_BUDGETS
    records = []
    panels = (("mq_val",) if args.late_timing else
              panel_pair(args.scenario, args.primary_panel) if args.primary_window else PANELS[args.scenario])
    for panel in panels:
        entry = batch["sets"][panel]
        queries = np.fromfile(args.plan / entry["queries"], "<f4").reshape(-1, DIM)
        gold = np.fromfile(args.plan / entry["gold"], "<u8").reshape(-1, 30)
        if len(queries) != len(gold) or len(queries) != entry["n"]:
            raise ValueError("query panel length mismatch")
        records.extend((panel, i, literal(q), row.tolist(), bool(tie))
                       for i, (q, row, tie) in enumerate(zip(queries, gold, tie_flags(corpus, live, queries))))
    db.execute("ANALYZE live")
    db.execute(MEASURE_FUNCTION)
    meta = {"arm": arm, "batch": batch["index"]}
    first = records[0][2]
    default = db.execute("EXPLAIN (FORMAT JSON) " + QUERY, (first,)).fetchone()[0]
    write(out["plans"], {**meta, "setting": "default", "plan": default})
    known = {}
    known_records = records
    if args.late_timing:
        # Use the same first non-tied query in both arms. One paired
        # exact/full check is diagnostic, rather than a panel estimate.
        known_records = [next(record for record in records if not record[-1])]
    for kind in ("exact", "full") if temporal else ("exact",):
        with db.transaction():
            configure(db, exact=kind == "exact")
            if kind == "full":
                # Prefer an incremental sort on the named index's distance
                # order. Every exhaustive query must still emit a DLI trace.
                db.execute("SET LOCAL enable_sort=off")
                db.execute("SELECT set_config('dli.temporal_budget',%s,true)", (str(FULL),))
            plan = db.execute("EXPLAIN (FORMAT JSON) " + KNOWN_QUERY, (first,)).fetchone()[0]
            want = ("Seq Scan", None) if kind == "exact" else ("Index Scan", INDEX)
            if scan_names(plan) != {want}:
                raise ValueError(f"wrong {kind} plan")
            write(out["plans"], {**meta, "setting": kind, "plan": plan})
            for panel, i, q, gold, tie in known_records:
                began = time.perf_counter()
                if kind == "full":
                    (ids,), (_, scored, _) = traced(db, KNOWN_QUERY, (q,))
                    if scored != len(live):
                        raise ValueError("exhaustive DLI did not score every live vector")
                else:
                    ids = db.execute(KNOWN_QUERY, (q,)).fetchone()[0]
                checked_ids(ids, live)
                row = {**meta, "setting": kind, "panel": panel, "query": i,
                       "ids": ids, "gold": gold, "recall": recall(ids, gold), "exact_tie": tie}
                if args.late_timing:
                    row.update(wall_s=time.perf_counter()-began)
                write(out["known"], row)
                known.setdefault((kind, panel), []).append(row)
    failures = []
    for (kind, panel), rows in known.items():
        raw = np.mean([row["recall"] for row in rows])
        kept = [row["recall"] for row in rows if not row["exact_tie"]]
        adjusted = float(np.mean(kept)) if kept else None
        result = {**meta, "kind": kind, "panel": panel, "raw": float(raw),
                  "tie_excluded": adjusted, "queries": len(rows), "excluded": len(rows)-len(kept)}
        write(out["gates"], result)
        if adjusted is None or adjusted < .995 or (raw < .995 and not args.primary_window):
            failures.append(result)
    if failures:
        raise ValueError(f"known-answer gate failed: {failures}")

    rng = random.Random(20261122 + batch["index"])
    order = list(grid)
    rng.shuffle(order)
    for value in order:
        with db.transaction():
            configure(db)
            db.execute("SELECT set_config(%s,%s,true)", (setting, str(value)))
            plan = db.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + QUERY, (first,)).fetchone()[0]
            if scan_names(plan) != {("Index Scan", INDEXES[arm])}:
                raise ValueError("wrong measured index plan")
            write(out["plans"], {**meta, "setting": value, "plan": plan})
            ordered = records[:]
            rng.shuffle(ordered)
            for _, _, q, _, _ in ordered[:min(20, len(ordered))]:
                db.execute(QUERY, (q,)).fetchone()
            for panel, i, q, gold, _ in ordered:
                ms, ids = db.execute("SELECT * FROM measure_temporal(%s::halfvec)", (q,)).fetchone()
                checked_ids(ids, live)
                scores = None
                trace_start = time.perf_counter()
                if temporal:
                    if bucket_census is not None and value == 50_000:
                        (untimed,), (slots, scores, fallbacks), selected = trace_buckets(db, q, bucket_census)
                        write(out["bucket_selections"], {**meta, "panel": panel, "query": i,
                                                        "generation": bucket_census["generation"],
                                                        "selected": selected, "scored": scores})
                    else:
                        (untimed,), (slots, scores, fallbacks) = traced(db, QUERY, (q,))
                    if ids != untimed:
                        raise ValueError("timed and traced IDs differ")
                row = {**meta, "setting": value, "panel": panel, "query": i,
                       "ms": ms, "scored": scores, "ids": ids, "recall": recall(ids, gold)}
                if args.primary_window and temporal:
                    row.update(posting_slots=slots, fallbacks=fallbacks, trace_ids=untimed)
                if args.late_timing:
                    row.update(gold=gold, trace_wall_s=time.perf_counter()-trace_start)
                write(out["rows"], row)


def build_control(db, arm, rows):
    if arm == "ivfflat":
        ddl = ("CREATE INDEX ivf_idx ON live USING ivfflat(embedding halfvec_cosine_ops) "
               f"WITH (lists={ivf_lists(rows)})")
    else:
        ddl = "CREATE INDEX hnsw_idx ON live USING hnsw(embedding halfvec_cosine_ops)"
        if arm == "hnsw_m4":
            ddl += " WITH (m=4, ef_construction=64)"
    db.execute(ddl)


def run(db, args, plan, out):
    # Match the established PostgreSQL control protocol. The pinned overlay
    # crashed in an IVFFlat parallel build during the local R3 validation.
    for ddl in ("CREATE EXTENSION vector", "CREATE EXTENSION lmi VERSION '0.4'",
                "CREATE EXTENSION dli", "SET jit=off", "SET max_parallel_workers_per_gather=0",
                "SET max_parallel_maintenance_workers=0", "SET hnsw.iterative_scan=off",
                "SET ivfflat.iterative_scan=off"):
        db.execute(ddl)
    corpus = np.memmap(args.corpus, dtype="<f2", mode="r").reshape(-1, DIM)[:plan["rows"]]
    if len(corpus) != plan["rows"]:
        raise ValueError("corpus shorter than plan")
    for arm in args.arms:
        db.execute(f"CREATE SCHEMA r3_{arm}")
        db.execute(f"SET search_path=r3_{arm},public")
        db.execute("CREATE TABLE live(id int PRIMARY KEY, embedding halfvec(768) NOT NULL)")
        if arm in ("e1", "e1r"):
            db.execute("CREATE INDEX temporal_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops) "
                       "WITH (temporal=true, recycle_postings=true)")
        iteration, occupied_training = 0, 0
        for batch in plan["batches"][:args.snapshots]:
            started = time.perf_counter()
            wal = db.execute("SELECT pg_current_wal_insert_lsn()").fetchone()[0]
            iteration, ids, events = mutate(db, args.plan, batch, corpus, arm, iteration,
                                           args.threads, out[f"publications-{arm}"])
            if args.scenario == "constant_r" and batch["deletes"] and arm in ("e1", "e1r"):
                reconcile_constant_r_cleanup(db, len(ids), {"arm": arm, "batch": batch["index"]}, out["cleanup"])
            occupied_training += sum(bool(e.get("retained_entries_copied", 0) == 0 and e["training"]
                                          and e["training"]["population"] > 5000 and e["target_level"] == 1)
                                     for e in events)
            build_seconds = None
            if batch["index"] == 0 and arm in CONTROLS:
                build_start = time.perf_counter()
                build_control(db, arm, plan["rows"])
                build_seconds = time.perf_counter()-build_start
            size, wal_bytes = db.execute("SELECT pg_relation_size(%s), "
                                         "pg_wal_lsn_diff(pg_current_wal_insert_lsn(),%s)",
                                         (INDEXES[arm], wal)).fetchone()
            census = (db.execute("SELECT dli_research.temporal_page_census('temporal_idx')").fetchone()[0]
                      if arm in ("e1", "e1r") else None)
            write(out["batches"], {"arm": arm, "batch": batch["index"], "live_count": len(ids),
                                  "live_sha256": batch["live_sha256"], "index_bytes": size,
                                  "wal_bytes": int(wal_bytes), "maintenance_and_build_s": time.perf_counter()-started,
                                  "build_seconds": build_seconds, "census": census})
            if args.primary_window:
                measure = args.primary_window[0] <= batch["index"] <= args.primary_window[1]
            else:
                measure = not args.late_timing or batch is plan["batches"][args.snapshots - 1]
            if measure:
                started = time.perf_counter()
                bucket_census = None
                if args.bucket_fixture:
                    from tools.classify_dli_pages import verify_active_buckets

                    bucket_census = capture_bucket_census(db, ids, census)
                    db.execute("CHECKPOINT")
                    datadir, relation = db.execute(
                        "SELECT current_setting('data_directory'), pg_relation_filepath('temporal_idx')"
                    ).fetchone()
                    decoded = verify_active_buckets(Path(datadir) / relation, bucket_census,
                                                    census["active_posting_pages"])
                    write(out["bucket_census"], {"arm": arm, "batch": batch["index"],
                                                 "decoded_active_pages": decoded, **bucket_census})
                if args.primary_window and args.scenario == "shift":
                    bucket_census = capture_bucket_census(db, ids, census)
                    write(out["bucket_census"], {"arm": arm, "batch": batch["index"], **bucket_census})
                capture(db, args, batch, arm, corpus, ids, out, bucket_census)
                if args.late_timing:
                    write(out["timing"], {"arm": arm, "batch": batch["index"],
                                          "capture_wall_s": time.perf_counter()-started})
            print(f"{args.scenario} {arm} batch={batch['index']} live={len(ids)} publications={iteration}", flush=True)
        if arm == "e1r" and not occupied_training:
            raise ValueError("E1R did not train an occupied destination")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "corpus", "out"):
        p.add_argument(name, type=Path)
    p.add_argument("--reference", type=Path)
    p.add_argument("--snapshots", type=int, required=True)
    p.add_argument("--late-timing", action="store_true")
    p.add_argument("--bucket-fixture", action="store_true")
    p.add_argument("--primary-window", type=int, nargs=2, metavar=("FIRST", "LAST"))
    p.add_argument("--primary-panel")
    p.add_argument("--arms", nargs="+", choices=INDEXES, required=True)
    p.add_argument("--threads", type=int, choices=range(1, 9), default=4)
    args = p.parse_args()
    plan = load_plan(args.plan, args.reference)
    args.scenario = plan["scenario"]
    args.source_rows = plan["rows"]
    if len(set(args.arms)) != len(args.arms) or args.scenario not in PANELS:
        p.error("invalid arm or scenario")
    if args.bucket_fixture and (args.late_timing or plan["rows"] != 60_000 or
                                args.scenario != "shift" or args.arms != ["e1", "e1r"]):
        p.error("bucket fixture requires a local 60K Shift plan and E1/E1R")
    if args.primary_window:
        if args.late_timing or args.bucket_fixture or args.reference is None:
            p.error("primary requires its pinned archived reference and exclusive mode")
        try:
            validate_scope(plan, args.arms, args.snapshots, args.primary_window, args.primary_panel)
        except ValueError as error:
            p.error(str(error))
    elif args.primary_panel is not None:
        p.error("primary panel requires a primary window")
    if args.late_timing:
        if (plan["rows"], plan["scenario"], plan["seed"], args.snapshots, len(plan["batches"]),
            plan["batches"][-1]["index"], args.arms) != (1_000_000, "shift", 20261121, 20, 20, 19, ["e1", "e1r"]):
            p.error("late timing requires the full pinned Shift plan and E1/E1R")
    elif not args.primary_window and not 1 <= args.snapshots <= (3 if plan["rows"] >= 1_000_000 else 5):
        p.error("invalid snapshot count")
    if plan["rows"] >= 1_000_000 and (
        args.reference is None or plan["rows"] != 1_000_000
        or sha256(args.corpus) != "f5868d6e002a6e73aea47491ee040a70a151406fe9e4552292428e2bfe0616e5"
    ):
        p.error("1M pilot requires a pinned corpus and archive parity")
    args.out.mkdir()
    bucket_export = args.bucket_fixture or (args.primary_window and args.scenario == "shift")
    with ExitStack() as stack:
        streams = {name: stack.enter_context((args.out / f"{name}.jsonl").open("x"))
                   for name in ("plans", "known", "gates", "batches", "rows",
                                *(f"publications-{arm}" for arm in args.arms),
                                *(("cleanup",) if args.scenario == "constant_r" else ()),
                                *(("timing",) if args.late_timing else ()),
                                *(("bucket_census", "bucket_selections") if bucket_export else ()))}
        # Prepared plans can survive planner-GUC changes. A fresh EXPLAIN
        # would then inspect a different plan from the cached execution.
        if not Path(os.environ.get("PGHOST", "")).is_absolute():
            p.error("a disposable PostgreSQL Unix socket is required")
        db = stack.enter_context(psycopg.connect(autocommit=True, prepare_threshold=None))
        run(db, args, plan, streams)
    (args.out / "COMPLETE").write_text("validation replay complete\n")


if __name__ == "__main__":
    main()
