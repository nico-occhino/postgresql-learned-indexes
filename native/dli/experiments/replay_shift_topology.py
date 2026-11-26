"""Replay the archived Qdrant publication counts on the pinned PostgreSQL AM."""
import argparse
import json
import os
from pathlib import Path

import numpy as np
import psycopg

from native.dli.experiments.analyze_r3_replication import file_hash, read_rows, verify_plan_identity
from native.dli.experiments.r3_validation import (
    DIM, KNOWN_QUERY, capture_bucket_census, checked_ids, configure, copy_rows, id_digest, load_plan, recall,
)
from native.dli.experiments.run_native300k import INDEX, QUERY, compact, scan_names
from native.dli.experiments.temporal_quality import literal, traced, write

BATCHES = (10, 11, 12)
BUDGET = 50_000
BUFFER = 5_000


def archived_counts(root):
    with (root / "SHA256SUMS").open() as source:
        hashes = {name.removeprefix("./"): checksum for checksum, name in
                  (line.rstrip("\n").split(maxsplit=1) for line in source)}
    prefix = "shift-E1"
    paths = [f"{prefix}/batches.jsonl", *(f"{prefix}/batch_{b:02d}/{name}" for b in BATCHES
                                          for name in ("topology.json", "rows.jsonl"))]
    for name in paths:
        if file_hash(root / name) != hashes[name]:
            raise ValueError(f"Qdrant archive checksum mismatch: {name}")
    return list(read_rows(root / prefix / "batches.jsonl"))


def learned_topology(census):
    return sorted((level["level"], len(level["buckets"]), sum(b["live"] for b in level["buckets"]))
                  for level in census["levels"])


def table_ids(db):
    return {r[0] for r in db.execute("SELECT id FROM live")}


def capture(db, out, label, batch, phase, queries, independent_gold=None):
    ids = table_ids(db)
    page_census = db.execute("SELECT dli_research.temporal_page_census('temporal_idx')").fetchone()[0]
    census = capture_bucket_census(db, ids, page_census)
    with db.transaction():
        configure(db, exact=True)
        plan = db.execute("EXPLAIN (FORMAT JSON) " + KNOWN_QUERY, (queries[0],)).fetchone()[0]
        if scan_names(plan) != {("Seq Scan", None)}:
            raise ValueError("exact reference did not use the heap scan")
        gold = [db.execute(KNOWN_QUERY, (q,)).fetchone()[0] for q in queries]
    if independent_gold is not None:
        if np.mean([recall(g, h) for g, h in zip(gold, independent_gold, strict=True)]) < .995:
            raise ValueError("snapshot exact SQL disagrees with shared gold")
        gold = independent_gold
    observations = []
    with db.transaction():
        configure(db)
        db.execute("SET LOCAL dli.temporal_budget=50000")
        plan = db.execute("EXPLAIN (FORMAT JSON) " + QUERY, (queries[0],)).fetchone()[0]
        if scan_names(plan) != {("Index Scan", INDEX)}:
            raise ValueError("unexpected diagnostic scan")
        for n, (q, expected) in enumerate(zip(queries, gold, strict=True)):
            (returned,), (slots, scored, _) = traced(db, QUERY, (q,))
            checked_ids(returned, ids)
            observations.append({"query": n, "ids": returned, "scored": scored, "posting_slots": slots,
                                 "recall": recall(returned, expected)})
    write(out, {"kind":"capture", "schedule":label, "batch":batch, "phase":phase,
                "live":len(ids), "live_sha256":id_digest(ids), "topology":learned_topology(census),
                "buffer":census["buffer_live"], "observations":observations, "plan":plan})


def run_pg(db, label, plan, root, corpus, qroot, qledger, out, events):
    db.execute(f"CREATE SCHEMA {label}")
    db.execute(f"SET search_path={label},public")
    db.execute("CREATE TABLE live(id int PRIMARY KEY, embedding halfvec(768) NOT NULL)")
    db.execute("""CREATE INDEX temporal_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops)
                  WITH (temporal=true, recycle_postings=true)""")
    learned = {}
    iteration, buffer = 0, 0
    for batch in plan["batches"][:13]:
        b = batch["index"]
        qbatch = qledger[b]
        if qbatch["live_sha256"] != batch["live_sha256"] or batch["deletes"]:
            raise ValueError("unexpected Shift live ledger or deletion")
        inserts = np.fromfile(root / f"batch_{b:02d}" / "insert.u32", "<u4")
        if len(inserts) != batch["inserts"]:
            raise ValueError("insert payload differs from plan")
        entry = batch["sets"]["mq_val"]
        queries = [literal(q) for q in np.fromfile(root / entry["queries"], "<f4").reshape(-1,DIM)]
        cursor = 0
        expected_layout = []
        if label == "qdrant_schedule":
            for event in qbatch["publications"]:
                count = event["published_output_points"]
                incoming = count - sum(learned.get(source, 0) for source in event["source_uuids"])
                learned[event["destination_uuid"]] = count
                expected_layout.append((incoming, event["target_level"], count))
        else:
            expected_layout = [(BUFFER, None, None)] * ((buffer + len(inserts)) // BUFFER)
        for incoming, level, count in expected_layout:
            needed = incoming - buffer
            if incoming < BUFFER or not 0 <= needed <= len(inserts) - cursor:
                raise ValueError("publication boundary cannot replay the archived input order")
            copy_rows(db, corpus, inserts[cursor:cursor+needed])
            cursor += needed
            boundary = (label == "qdrant_schedule" and b == 11 and level == 3
                        or label == "postgres_schedule" and b == 12 and cursor <= 10_000)
            if boundary:
                capture(db, out, label, b, f"before-{iteration+1}", queries)
            iteration += 1
            event = compact(db, events, iteration, False, 4, export_mode="sample")
            if not event["published"] or (level is not None and (event["target_level"], event["entries"]) != (level,count)):
                raise ValueError(f"publication differs at {b}/{iteration}")
            if boundary:
                capture(db, out, label, b, f"after-{iteration}", queries)
            buffer = 0
        if cursor < len(inserts):
            copy_rows(db, corpus, inserts[cursor:])
        buffer += len(inserts) - cursor
        ids = table_ids(db)
        if len(ids) != batch["live_count"] or id_digest(ids) != batch["live_sha256"]:
            raise ValueError(f"live-set mismatch at batch {b}")
        if b in BATCHES:
            gold = np.fromfile(root / entry["gold"], "<u8").reshape(-1,30).tolist()
            capture(db, out, label, b, "snapshot", queries, gold)
            if label == "qdrant_schedule":
                census = db.execute("SELECT dli_research.temporal_bucket_census('temporal_idx')").fetchone()[0]
                reference = json.loads((qroot / "shift-E1" / f"batch_{b:02d}" / "topology.json").read_text())
                learned_ref = sorted((x["level"],x["buckets"],x["live"]) for x in reference["members"] if x["level"])
                buffer_ref = sum(x["live"] for x in reference["members"] if not x["level"])
                if learned_topology(census) != learned_ref or census["buffer_live"] != buffer_ref:
                    raise ValueError(f"physical level counts differ at batch {b}")
        print(f"{label} batch={b} live={len(ids)} publications={iteration}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "reference", "corpus", "qdrant", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    if not Path(os.environ.get("PGHOST","")).is_absolute():
        parser.error("a private PostgreSQL Unix socket is required")
    plan = load_plan(args.plan, args.reference)
    verify_plan_identity(args.plan, args.qdrant / "plans" / "shift")
    qledger = archived_counts(args.qdrant)
    corpus = np.memmap(args.corpus, dtype="<f2", mode="r").reshape(-1,DIM)[:plan["rows"]]
    args.out.mkdir()
    with psycopg.connect(autocommit=True, prepare_threshold=None) as db, (args.out / "captures.jsonl").open("x") as out:
        for sql in ("CREATE EXTENSION vector", "CREATE EXTENSION lmi VERSION '0.4'", "CREATE EXTENSION dli",
                    "SET jit=off", "SET max_parallel_workers_per_gather=0"):
            db.execute(sql)
        for label in ("postgres_schedule","qdrant_schedule"):
            with (args.out / f"{label}-publications.jsonl").open("x") as events:
                run_pg(db,label,plan,args.plan,corpus,args.qdrant,qledger,out,events)
        for b in BATCHES:
            path=args.qdrant / "shift-E1" / f"batch_{b:02d}" / "rows.jsonl"
            rows=sorted((r for r in read_rows(path) if (r["set"],r["policy"],r["budget"]) == ("mq_val","mdn_code",BUDGET)),
                        key=lambda r:r["query"])
            if [r["query"] for r in rows] != list(range(32)):
                raise ValueError("Qdrant MQ validation panel does not pair")
            write(out,{"kind":"qdrant_reference","batch":b,"observations":[
                {"query":r["query"],"recall":r["recall30"]/30,"scored":r["scored_total"]} for r in rows]})
    (args.out / "COMPLETE").write_text("Shift topology diagnostic complete\n")


if __name__ == "__main__":
    main()
