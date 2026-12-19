"""A full CLI search over more rows than fit in a 1 GB candidate array.

Usage: large_scan.py SOCKET ROWS build|search. Disposable server. ROWS above 67,108,864 exercise the limit; the rows have only
8 dimensions and two buckets. The search must score every row and return the same 30 distances as a sequential scan.
"""
import sys

import psycopg
import torch

from native.cli.trainer import Router

socket, rows, step = sys.argv[1], int(sys.argv[2]), sys.argv[3]
QUERY = "'[1,2,3,4,5,6,7,8]'::halfvec"
if step == "build":
    with psycopg.connect(host=socket, user="task43", dbname="postgres", autocommit=True) as db:
        db.execute("CREATE DATABASE large")
with psycopg.connect(host=socket, user="task43", dbname="large", autocommit=True) as db:
    if step == "build":
        for extension in ("vector", "lmi VERSION '0.4'", "cli"):
            db.execute("CREATE EXTENSION " + extension)
        db.execute("CREATE TABLE live(id int, embedding halfvec(8) NOT NULL) WITH (autovacuum_enabled=off)")
        db.execute("INSERT INTO live SELECT i, array_to_halfvec(ARRAY[1+i%97,1+i%89,1+i%83,1+i%79,1+i%73,1+i%71,1+i%67,1+i%61]::real[],"
                   "8,false) FROM generate_series(1," + str(rows) + ") i")
        torch.manual_seed(1)
        seal = db.execute("SELECT cli_research.heap_digest('live','embedding')").fetchone()[0]
        with db.transaction():
            for name, value in (("model", Router(8, 4, 2).encode().hex()), ("heap_digest", seal), ("entropy", "0"),
                                ("bucket_max", str(rows)), ("imbalance", "off")):
                db.execute("SELECT set_config(%s,%s,true)", ("cli.build_" + name, value))
            db.execute("CREATE INDEX cli_idx ON live USING cli (embedding cli_research.halfvec_cosine_ops)")
        sys.exit()
    notices = []
    db.add_notice_handler(lambda d: notices.append(d.message_primary))
    sql = f"SELECT embedding <=> {QUERY} FROM live ORDER BY embedding <=> {QUERY} LIMIT 30"
    exact = db.execute(sql.replace("ORDER BY embedding", "ORDER BY 0+(embedding").replace(" LIMIT", ") LIMIT")).fetchall()
    db.execute("LOAD 'vector'")
    for name, value in (("enable_seqscan", "off"), ("cli.trace_search", "on"), ("cli.search_budget", str(2 * rows))):
        db.execute("SELECT set_config(%s,%s,false)", (name, value))
    plan = "\n".join(x[0] for x in db.execute("EXPLAIN " + sql))
    assert "cli_idx" in plan, plan
    found = db.execute(sql).fetchall()
    assert f"scored={rows}" in " ".join(notices), notices
    assert found == exact, (found[:3], exact[:3])
    print(f"full search over {rows} rows: complete, and equal to the sequential scan")
