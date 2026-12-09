"""Measure temporal E1 publications on a canonical SISAP23 prefix."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import time

import numpy as np
import psycopg

try:
    # Resource high-water accounting is available on the Linux PBS/WSL runner,
    # while the pure schedule helpers are also imported by Windows tests.
    import resource
except ImportError:  # pragma: no cover - platform-specific reporting branch
    resource = None

from native.dli.compaction_plan import plan_drain
from native.dli.experiments.preflight import digest, read_json_lines
from native.dli.experiments.sample_temporal_resources import capture
from native.dli.experiments.run_native300k import FULL, INDEX, QUERY, compact, copy_into, scan_names, write

DEFAULT_ROWS = 1_000_000
LEVEL_FOUR_ROWS = 5_500_000
FULL_CORPUS_ROWS = 10_120_191
BUFFER_ROWS = 5_000


def supports_row_count(rows):
    """Allow complete publication boundaries and the pinned SISAP23 full tail."""
    return ((BUFFER_ROWS <= rows <= LEVEL_FOUR_ROWS and rows % BUFFER_ROWS == 0)
            or rows == FULL_CORPUS_ROWS)


def scratch_floor(rows):
    """Lower bound before heap/page headers, WAL, and training temporaries."""
    levels = []
    postings = rows
    for _ in range(rows // BUFFER_ROWS):
        plan = plan_drain(BUFFER_ROWS, 10, BUFFER_ROWS, levels)
        target = plan.target_level
        postings += plan.output_points
        levels.extend([0] * (target - len(levels)))
        levels[:target] = [0] * (target - 1) + [plan.output_points]
    posting_bytes = ((postings + 4) // 5) * 8192
    # One binary input copy plus both heaps must coexist until the run ends.
    staged_vector_bytes = 3 * rows * 768 * 2
    return posting_bytes + staged_vector_bytes


def run(db, args):
    for statement in (
        "CREATE EXTENSION vector",
        "CREATE EXTENSION lmi VERSION '0.4'",
        "CREATE EXTENSION dli",
        "CREATE TABLE incoming(id int PRIMARY KEY, embedding halfvec(768) NOT NULL)",
        "CREATE TABLE queries(LIKE incoming INCLUDING ALL)",
        "CREATE TABLE live(LIKE incoming INCLUDING ALL)",
        "CREATE INDEX temporal_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops) "
        + ("WITH(temporal=true, recycle_postings=true, recycle_drained_buffer=true, recycle_buffer_anchors=true, "
           "recycle_metadata=true)" if args.recycle_drained else
           "WITH(temporal=true, recycle_postings=true)" if args.recycle_postings else "WITH(temporal=true)"),
        "SET max_parallel_workers_per_gather=0",
        "SET jit=off",
        "SET work_mem='96MB'",
    ):
        db.execute(statement)
    copy_into(db, "incoming", args.directory / "prefix.copy")
    copy_into(db, "queries", args.queries)
    backend = db.execute("SELECT pg_backend_pid()").fetchone()[0]
    db.execute("SET track_io_timing=on")
    db.execute("SET track_wal_io_timing=on")
    beginning = time.perf_counter()
    levels = []
    backend_peak = 0
    models = {}
    with ((args.directory / "publications.jsonl").open("x") as events,
          (args.directory / "resources.jsonl").open("x") as resources,
          (args.directory / "memory-phases.jsonl").open("x") as phases):
        for i in range(1, args.rows // BUFFER_ROWS + 1):
            free_before = shutil.disk_usage(args.directory).free
            if free_before < args.scratch_reserve_bytes:
                raise ValueError(f"scratch reserve reached before publication {i}: {free_before} free bytes")
            db.execute("INSERT INTO live SELECT * FROM incoming WHERE id>%s AND id<=%s ORDER BY id",
                       ((i - 1) * BUFFER_ROWS, i * BUFFER_ROWS))
            p = plan_drain(BUFFER_ROWS, 10, BUFFER_ROWS, levels)

            def observe(phase):
                snapshot = capture(args.directory, backend, os.getpid())
                if phase in {"before_export", "after_commit"}:
                    db.execute("SELECT pg_stat_force_next_flush()")
                    snapshot["postgres_stats"] = db.execute("""
                        SELECT jsonb_build_object(
                            'io', (SELECT jsonb_agg(to_jsonb(io)) FROM pg_stat_io io
                                   WHERE io.backend_type = 'client backend'),
                            'wal', (SELECT to_jsonb(wal) FROM pg_stat_wal wal)
                        )
                    """).fetchone()[0]
                write(phases, {"iteration": i, "phase": phase, **snapshot})

            monitor = observe if p.target_level >= 3 else None
            if monitor:
                monitor("before_export")
            event = compact(db, events, i, False, args.threads, args.training_chunk_rows,
                            export_mode=args.training_export, observe=monitor)
            if monitor:
                monitor("after_commit")
            if (not event["published"] or event["generation"] != i+1 or p.target_level != event["target_level"]
                    or p.output_points != event["entries"] or
                    event["assigned"] != p.output_points - p.target_existing_points):
                raise ValueError(f"invalid native schedule at step {i}")
            key = (event["model_root"],event["model_sha256"])
            if p.target_existing_points and (not event["model_reused"] or models[p.target_level] != key):
                raise ValueError(f"invalid reuse at step {i}")
            levels.extend([0] * (p.target_level-len(levels)))
            levels[:p.target_level] = [0] * (p.target_level-1) + [p.output_points]
            models[p.target_level] = key
            status = Path(f"/proc/{backend}/status").read_text()
            peak = next(int(row.split()[1]) for row in status.splitlines() if row.startswith("VmHWM:"))
            backend_peak = max(backend_peak, peak)
            free_after = shutil.disk_usage(args.directory).free
            write(resources, {"iteration": i, "free_bytes_before": free_before, "free_bytes_after": free_after,
                              "backend_rss_kib_high_water": peak, "index_bytes": event["index_bytes"]})
            if free_after < args.scratch_reserve_bytes:
                raise ValueError(f"scratch reserve reached after publication {i}: {free_after} free bytes")
            if i % 10 == 0 or p.target_level >= 3:
                print(f"{i * BUFFER_ROWS} rows, levels={levels}, index_bytes={event['index_bytes']}, backend_RSS_KiB={peak}",
                      flush=True)
    # The temporal publication schedule drains only complete 5K buffers.
    # The canonical SISAP23 corpus has a 191-row tail; keep those rows in the
    # mutable serving buffer instead of inventing a partial learned publication.
    published_rows = (args.rows // BUFFER_ROWS) * BUFFER_ROWS
    tail_rows = args.rows - published_rows
    if tail_rows:
        db.execute("INSERT INTO live SELECT * FROM incoming WHERE id>%s AND id<=%s ORDER BY id",
                   (published_rows, args.rows))
    if (sum(levels) != published_rows
            or db.execute("SELECT count(*) FROM live").fetchone()[0] != args.rows):
        raise ValueError("pilot did not ingest its full prefix")
    elapsed = time.perf_counter()-beginning

    # This scale diagnostic uses its own exact SQL on the selected prefix. Its
    # three query checks are separate from the 300K performance panels.
    with db.transaction():
        for qid in (1,1001,1002):
            q = db.execute("SELECT embedding::text FROM queries WHERE id=%s",(qid,)).fetchone()[0]
            db.execute("SET LOCAL enable_seqscan=on")
            db.execute("SET LOCAL enable_indexscan=off")
            db.execute("SET LOCAL enable_bitmapscan=off")
            db.execute("SET LOCAL enable_indexonlyscan=off")
            exact_plan = db.execute("EXPLAIN (FORMAT JSON) "+QUERY,(q,)).fetchone()[0]
            if scan_names(exact_plan) != {("Seq Scan",None)}:
                raise ValueError("resource pilot exact plan is not sequential")
            exact = db.execute(QUERY,(q,)).fetchone()[0]
            db.execute("SET LOCAL enable_seqscan=off")
            db.execute("SET LOCAL enable_indexscan=on")
            db.execute("SELECT set_config('dli.temporal_budget',%s,true)",(str(FULL),))
            plan = db.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) "+QUERY,(q,)).fetchone()[0]
            if scan_names(plan) != {("Index Scan",INDEX)}:
                raise ValueError("resource pilot did not use the temporal index")
            actual = db.execute(QUERY,(q,)).fetchone()[0]
            if len(actual)!=30 or len(set(actual))!=30:
                raise ValueError(f"underfilled exhaustive route for {qid}")
            # Re-score both lists in their returned order. Equal cosine ties
            # may permute IDs, but any changed score or rank fails the audit.
            scores = dict(db.execute(
                "SELECT id, embedding <=> %s::halfvec FROM live WHERE id=ANY(%s)",
                (q, sorted(set(actual) | set(exact))),
            ).fetchall())
            exact_scores = [scores[row_id] for row_id in exact]
            actual_scores = [scores[row_id] for row_id in actual]
            if actual_scores != exact_scores:
                raise ValueError(f"ordered pgvector distances differ from exact SQL for {qid}")
            with (args.directory / "audits.jsonl").open("a") as out:
                write(out, {"qid": qid, "actual": actual, "exact": exact,
                            "ordered_ids_match": actual == exact,
                            "actual_scores": actual_scores, "exact_scores": exact_scores,
                            "exact_plan": exact_plan, "plan": plan})
    quality = None
    if args.quality:
        # Preregistered query-quality phase on the final hierarchy (see temporal_quality.py).
        from native.dli.experiments.temporal_quality import measure_quality
        quality = measure_quality(db, args.quality, args.directory, args.rows, tail_rows,
                                  budgets=args.quality_budgets, log=lambda m: print(m, flush=True))
    events = read_json_lines(args.directory / "publications.jsonl")
    census = None
    if db.execute("SELECT to_regprocedure('dli_research.temporal_page_census(regclass)') IS NOT NULL").fetchone()[0]:
        census = db.execute("SELECT dli_research.temporal_page_census('temporal_idx')").fetchone()[0]
    # The final corpus may have a short mutable-buffer tail after the last
    # complete 5K publication. Read the relation size after that insert so the
    # recorded final size includes its actual pages.
    final_index_bytes = db.execute("SELECT pg_relation_size('temporal_idx')").fetchone()[0]
    return {"status":"passed","scope":"SISAP23 temporal E1 resource pilot","rows":args.rows,"publications":len(events),
            "final_level_populations":levels,"exhaustive_sql_audits":3,
            "learned_postings_written":sum(e["entries"] for e in events),
            "training_events":sum(e["training"] is not None for e in events),
            "insert_and_maintenance_seconds":elapsed,"backend_peak_rss_kib":backend_peak,
            "client_peak_rss_kib":(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                                   if resource is not None else None),
            "index_bytes":final_index_bytes,"maintenance_wal_bytes":sum(e["wal_bytes"] for e in events),
            "deep_publications":[e for e in events if e["target_level"] >= 3],
            "scratch_reserve_bytes":args.scratch_reserve_bytes,
            "index_peak_bytes":max(final_index_bytes, *(e["index_bytes"] for e in events)),
            "recycle_postings":args.recycle_postings, "recycle_drained":args.recycle_drained,
            "unpinned_fixture":args.unpinned_fixture,
            "final_page_census":census,
            "final_buffered_rows":tail_rows, "quality":quality}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("corpus",type=Path)
    p.add_argument("queries",type=Path)
    p.add_argument("directory",type=Path)
    p.add_argument("--rows", type=int, default=DEFAULT_ROWS, help="prefix rows, in 5K publications")
    p.add_argument("--scratch-reserve-gib", type=int, default=0,
                   help="refuse to start another publication below this filesystem-free threshold")
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--training-chunk-rows",type=int,default=100_000)
    p.add_argument("--recycle-postings", action="store_true")
    p.add_argument("--unpinned-fixture", action="store_true",
                   help="local tests only: skip the canonical-corpus pin (never passed by the PBS job)")
    p.add_argument("--recycle-drained", action="store_true",
                   help="also reuse drained buffer chains, buffer anchors and obsolete metadata (page-leak fix)")
    p.add_argument("--training-export", choices=("range", "full", "sample"), default="sample")
    p.add_argument("--quality", type=Path,
                   help="run the preregistered query-quality phase with this hash-checked input directory")
    p.add_argument("--quality-budgets", type=lambda v: [int(x) for x in v.split(",")],
                   help="override the manifest budgets (local smoke tests only)")
    a = p.parse_args()
    if a.quality_budgets and not a.quality:
        p.error("--quality-budgets requires --quality")
    if not supports_row_count(a.rows):
        p.error("rows must be a multiple of 5,000 through 5,500,000, or the full 10,120,191-row corpus")
    if a.scratch_reserve_gib < 0 or a.threads < 1:
        p.error("scratch reserve must be nonnegative and threads positive")
    a.scratch_reserve_bytes = a.scratch_reserve_gib << 30
    if a.training_chunk_rows < 1:
        p.error("resource pilot requires positive bounded training chunks")
    a.scratch_floor_bytes = scratch_floor(a.rows)
    free_bytes = shutil.disk_usage(a.directory.parent).free
    if free_bytes < a.scratch_floor_bytes + a.scratch_reserve_bytes:
        p.error(f"scratch has {free_bytes} free bytes, below the posting and staging floor "
                f"plus reserve ({a.scratch_floor_bytes + a.scratch_reserve_bytes} bytes)")
    source = Path(__file__).resolve().parents[2] / "lmi/experiments"
    pin = json.loads((source / "sisap10m_router_pin.json").read_text())
    expected = json.loads((Path(__file__).with_name("verified_temporal300k_exact.json")).read_text())
    if a.unpinned_fixture:
        print("LOCAL FIXTURE: corpus pin not checked; this run is not evidence", flush=True)
    elif digest(a.corpus)!=pin["corpus_sha256"] or digest(a.queries)!=expected["input_manifest"]["sha256"]["queries.copy"]:
        raise ValueError("pilot inputs do not match their source pins")
    sys.path.insert(0,str(source))
    from sisap300k_prepare import write_copy

    a.directory.mkdir()
    raw = np.memmap(a.corpus,dtype="<f2",shape=(a.rows,768),mode="r")
    prefix_sha, rows = write_copy(a.directory/"prefix.copy",(raw[i:i+4096] for i in range(0,a.rows,4096)),
                                  768,"halfvec")
    if rows != a.rows:
        raise ValueError("unexpected pilot prefix")
    with psycopg.connect("",autocommit=True) as db:
        summary = run(db,a)
    summary.update(canonical_corpus_sha256=pin["corpus_sha256"], prefix_copy_sha256=prefix_sha,
                   scratch_floor_bytes=a.scratch_floor_bytes)
    with (a.directory/"validation.json").open("x") as stream:
        json.dump(summary,stream,indent=2,allow_nan=False)
        stream.write("\n")
    print(json.dumps({k:v for k,v in summary.items() if k!="deep_publications"}),flush=True)


if __name__ == "__main__":
    main()
