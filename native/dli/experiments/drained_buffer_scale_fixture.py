"""Paired 150K physical ownership check for drained-buffer reuse."""
import argparse
import json
import os
from pathlib import Path

import numpy as np
import psycopg

from native.dli.experiments.r3_validation import DIM, copy_rows
from native.dli.experiments.run_native300k import compact
from native.dli.experiments.temporal_quality import literal
from native.dli.experiments.sustained_maintenance import audit

ROWS = 150_000


def run(db, corpus, queries, out, arm):
    db.execute(f"CREATE SCHEMA {arm}")
    db.execute(f"SET search_path={arm},public")
    db.execute("CREATE TABLE live(id int PRIMARY KEY, embedding halfvec(768) NOT NULL)")
    db.execute(f"""CREATE INDEX temporal_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops)
                   WITH (temporal=true,recycle_postings=true,recycle_drained_buffer={str(arm=='reuse').lower()})""")
    events = []
    with (out / f"{arm}.jsonl").open("x") as stream:
        for offset in range(0,ROWS,5000):
            copy_rows(db,corpus,np.arange(offset+1,offset+5001,dtype="<u4"))
            event = compact(db,stream,offset//5000+1,False,2,export_mode="sample")
            if not event["published"]:
                raise ValueError("unexpected unpublished batch")
            events.append(event)
    check = audit(db,queries,set(range(1,ROWS+1)))
    check.update(
        physical_bytes=db.execute("SELECT pg_relation_size('temporal_idx')").fetchone()[0],
        publication_count=len(events),
        drained_pages_reused=sum(e["buffer_posting_pages_reused"] for e in events),
        wal_bytes=sum(e["wal_bytes"] for e in events),
    )
    return check


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    if not Path(os.environ.get("PGHOST","")).is_absolute():
        parser.error("a private PostgreSQL socket is required")
    source = np.memmap(args.corpus,dtype="<f2",mode="r").reshape(-1,DIM)
    rows = source[2_700_000:2_700_000+ROWS]
    queries = [literal(q) for q in source[2_700_000+ROWS:2_700_003+ROWS]]
    args.output.mkdir()
    with psycopg.connect(autocommit=True,prepare_threshold=None) as db:
        for sql in ("CREATE EXTENSION vector","CREATE EXTENSION lmi","CREATE EXTENSION dli"):
            db.execute(sql)
        arms = {name:run(db,rows,queries,args.output,name) for name in ("sealed_only","reuse")}
    base,new = arms["sealed_only"],arms["reuse"]
    if base["drained_pages_reused"] or new["drained_pages_reused"] <= 0:
        raise ValueError("drained reuse treatment did not execute as configured")
    if base["live_sha256"] != new["live_sha256"] or [r["ids"] for r in base["queries"]] != [r["ids"] for r in new["queries"]]:
        raise ValueError("physical recycling changed live results")
    (args.output / "summary.json").write_text(json.dumps(arms,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
