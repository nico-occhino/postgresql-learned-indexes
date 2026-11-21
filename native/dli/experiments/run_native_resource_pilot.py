"""Measure the first level-three E1 publication on the canonical 1M prefix."""
import argparse
import json
from pathlib import Path
import resource
import sys
import time

import numpy as np
import psycopg

from native.dli.compaction_plan import plan_drain
from native.dli.experiments.preflight import digest, read_json_lines
from native.dli.experiments.run_native300k import FULL, INDEX, QUERY, compact, copy_into, scan_names, write

COUNT = 1_000_000


def run(db, args):
    for statement in (
        "CREATE EXTENSION vector",
        "CREATE EXTENSION lmi VERSION '0.4'",
        "CREATE EXTENSION dli",
        "CREATE TABLE incoming(id int PRIMARY KEY, embedding halfvec(768) NOT NULL)",
        "CREATE TABLE queries(LIKE incoming INCLUDING ALL)",
        "CREATE TABLE live(LIKE incoming INCLUDING ALL)",
        "CREATE INDEX temporal_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops) WITH(temporal=true)",
        "SET max_parallel_workers_per_gather=0",
        "SET jit=off",
        "SET work_mem='96MB'",
    ):
        db.execute(statement)
    copy_into(db, "incoming", args.directory / "prefix.copy")
    copy_into(db, "queries", args.queries)
    backend = db.execute("SELECT pg_backend_pid()").fetchone()[0]
    beginning = time.perf_counter()
    levels = []
    backend_peak = 0
    models = {}
    with (args.directory / "publications.jsonl").open("x") as events:
        for i in range(1, COUNT//5000+1):
            db.execute("INSERT INTO live SELECT * FROM incoming WHERE id>%s AND id<=%s ORDER BY id",
                       ((i-1)*5000,i*5000))
            event = compact(db,events,i,False,args.threads,args.training_chunk_rows)
            p = plan_drain(5000,10,5000,levels)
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
            if i % 10 == 0 or p.target_level == 3:
                print(f"{i*5000} rows, levels={levels}, index_bytes={event['index_bytes']}, backend_RSS_KiB={peak}",
                      flush=True)
    if sum(levels) != COUNT or db.execute("SELECT count(*) FROM live").fetchone()[0] != COUNT:
        raise ValueError("pilot did not ingest its full prefix")
    elapsed = time.perf_counter()-beginning

    # This scale diagnostic uses its own exact SQL on the 1M prefix. Its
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
                raise ValueError(f"underfilled 1M exhaustive route for {qid}")
            if set(actual) != set(exact):
                stmt = "SELECT embedding <=> %s::halfvec FROM live WHERE id=ANY(%s) ORDER BY 1"
                if db.execute(stmt,(q,actual)).fetchall()!=db.execute(stmt,(q,exact)).fetchall():
                    raise ValueError(f"1M route differs from exact SQL for {qid}")
            with (args.directory/"audits.jsonl").open("a") as out:
                write(out,{"qid":qid,"actual":actual,"exact":exact,"plan":plan})
    events = read_json_lines(args.directory / "publications.jsonl")
    return {"status":"passed","scope":"local 1M resource pilot","rows":COUNT,"publications":len(events),
            "final_level_populations":levels,"exhaustive_sql_audits":3,
            "learned_postings_written":sum(e["entries"] for e in events),
            "training_events":sum(e["training"] is not None for e in events),
            "insert_and_maintenance_seconds":elapsed,"backend_peak_rss_kib":backend_peak,
            "client_peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "index_bytes":events[-1]["index_bytes"],"maintenance_wal_bytes":sum(e["wal_bytes"] for e in events),
            "compaction_level_3":[e for e in events if e["target_level"] == 3]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("corpus",type=Path)
    p.add_argument("queries",type=Path)
    p.add_argument("directory",type=Path)
    p.add_argument("--threads",type=int,default=4)
    p.add_argument("--training-chunk-rows",type=int,default=100_000)
    a = p.parse_args()
    if a.training_chunk_rows < 1:
        p.error("resource pilot requires positive bounded training chunks")
    source = Path(__file__).resolve().parents[2] / "lmi/experiments"
    pin = json.loads((source / "sisap10m_router_pin.json").read_text())
    expected = json.loads((Path(__file__).with_name("verified_temporal300k_exact.json")).read_text())
    if digest(a.corpus)!=pin["corpus_sha256"] or digest(a.queries)!=expected["input_manifest"]["sha256"]["queries.copy"]:
        raise ValueError("pilot inputs do not match their source pins")
    sys.path.insert(0,str(source))
    from sisap300k_prepare import write_copy

    a.directory.mkdir()
    raw = np.memmap(a.corpus,dtype="<f2",shape=(COUNT,768),mode="r")
    prefix_sha, rows = write_copy(a.directory/"prefix.copy",(raw[i:i+4096] for i in range(0,COUNT,4096)),
                                  768,"halfvec")
    if rows != COUNT:
        raise ValueError("unexpected pilot prefix")
    with psycopg.connect("",autocommit=True) as db:
        summary = run(db,a)
    summary.update(canonical_corpus_sha256=pin["corpus_sha256"],prefix_copy_sha256=prefix_sha)
    with (a.directory/"validation.json").open("x") as stream:
        json.dump(summary,stream,indent=2,allow_nan=False)
        stream.write("\n")
    print(json.dumps({k:v for k,v in summary.items() if k!="compaction_level_3"}),flush=True)


if __name__ == "__main__":
    main()
