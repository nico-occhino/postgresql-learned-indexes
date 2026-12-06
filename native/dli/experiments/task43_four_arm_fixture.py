"""Disposable cross-arm SQL request check; accepts only the 2K fixture DBs."""
import json
import os
import sys

import psycopg

from native.dli.experiments.task43_filtered_request import (
    audit_cap_plan, prepare_cap, request_cap,
)
from native.dli.experiments.task43_plan_gate import require_plan


stage = sys.argv[1]
rows = []
for arm, method, budget in (
    ("hnsw", "hnsw", 80),
    ("ivfflat", "ivfflat", 1),
    ("e1", "dli", 1000),
    ("dli_best", "dli", 1000),
):
    dsn = f"host={stage}/socket port=54491 dbname=task43_{arm}"
    with psycopg.connect(dsn, autocommit=True) as db:
        if db.execute("SELECT count(*) FROM live").fetchone()[0] != 2000:
            raise ValueError("not a disposable 2K fixture")
        prepare_cap(db)
        query = "[1,0.2,0.1]"
        with db.transaction():
            db.execute("SET LOCAL enable_indexscan=off")
            db.execute("SET LOCAL enable_bitmapscan=off")
            plan = db.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) "
                              "SELECT id FROM live WHERE payload_r < 3000 "
                              "ORDER BY embedding <=> %s::halfvec,id LIMIT 30",
                              (query,)).fetchone()[0]
            require_plan(plan, relation="live")
            gold = db.execute("SELECT id,embedding <=> %s::halfvec AS distance "
                              "FROM live WHERE payload_r < 3000 "
                              "ORDER BY distance,id LIMIT 30", (query,)).fetchall()
        named = audit_cap_plan(db, method, budget, "t_idx", query,
                               "r", 3000, 1000)
        reply = request_cap(db, 0, method, budget, query, "r", 3000, 1000)
        if tuple(gold) != reply.reply.rows:
            raise ValueError(f"{arm} filtered top-30 differs from exact")
        rows.append({"arm": arm, "named_plan": named, "top30_exact": True,
                     "raw_candidates": reply.raw_candidates,
                     "qualifying_candidates": reply.qualifying_candidates,
                     "index_scored": reply.index_scored,
                     "rerank_scored": reply.rerank_scored,
                     "total_scored": reply.reply.scored})
out = {"status": "disposable 2K integration fixture", "rows": rows}
open(os.path.join(stage, "four-arm-request.json"), "w").write(
    json.dumps(out, indent=2, sort_keys=True) + "\n")
print(json.dumps(out, sort_keys=True))
