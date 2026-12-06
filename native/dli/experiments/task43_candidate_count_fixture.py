"""Read-only raw-candidate census on a disposable, at-most-2K-row fixture.

Run once for each named index. The caller creates the fixture and index in a
fresh research database; this script never creates, updates or deletes rows.
It refuses larger relations so it cannot silently become the 100K rehearsal.
"""
import argparse
import json
import os

from native.dli.experiments.task43_filter_policy import (
    FPG_SCAN_SETTINGS, apply_fpg_scan_settings, candidate_cap,
)
from native.dli.experiments.task43_plan_gate import require_plan
from native.dli.experiments.task43_shard_query import SETTINGS


SELECTIVITIES = ("1", "0.3", "0.1")
SCAN_SQL = "SELECT id FROM live ORDER BY embedding <=> %s::halfvec LIMIT %s"


def count_fixture(db, method, index_name, budget, query, iterative):
    if method not in SETTINGS or not index_name or budget < 1:
        raise ValueError("invalid named scan setting")
    if iterative not in ("off", "strict_order", "relaxed_order"):
        raise ValueError("invalid iterative scan mode")
    if (method == "hnsw" and iterative == "relaxed_order") or (
        method == "ivfflat" and iterative == "strict_order") or (
        method == "dli" and iterative != "off"
    ):
        raise ValueError("iterative mode does not match the arm")
    live = db.execute("SELECT count(*) FROM live").fetchone()[0]
    if not 30 <= live <= 2000:
        raise ValueError("only a disposable 30–2,000-row fixture is permitted")
    observations = []
    for selectivity in SELECTIVITIES:
        cap = candidate_cap(live, selectivity)
        with db.transaction():
            db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            db.execute("SET LOCAL enable_seqscan=off")
            db.execute("SELECT set_config(%s,%s,true)", (SETTINGS[method][0], str(budget)))
            apply_fpg_scan_settings(db, method)
            if method in ("hnsw", "ivfflat"):
                db.execute("SELECT set_config(%s,%s,true)",
                           (method + ".iterative_scan", iterative))
            explain = db.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + SCAN_SQL,
                                 (query, cap)).fetchone()[0]
            named = require_plan(explain, index_name=index_name)
            ids = [row[0] for row in db.execute(SCAN_SQL, (query, cap)).fetchall()]
        if len(set(ids)) != len(ids) or len(ids) > cap:
            raise ValueError("duplicate or over-cap raw candidates")
        observations.append({"s": selectivity, "cap": cap,
                             "raw_candidates": len(ids), "short_of_cap": len(ids) < cap,
                             "plan": named, "explain": explain})
    return {"fixture_live": live, "method": method, "index": index_name,
            "budget": budget, "iterative_scan": iterative,
            "frozen_scan_settings": list(FPG_SCAN_SETTINGS[method]),
            "observations": observations}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--method", choices=sorted(SETTINGS), required=True)
    parser.add_argument("--index", required=True)
    parser.add_argument("--budget", type=int, required=True)
    parser.add_argument("--query", default="[1,0.2,0.1]")
    parser.add_argument("--iterative", choices=("off", "strict_order", "relaxed_order"),
                        required=True)
    args = parser.parse_args()
    dsn = os.environ.get("TASK43_TEST_DSN")
    if not dsn:
        parser.error("TASK43_TEST_DSN must point to a fresh disposable research database")
    import psycopg
    with psycopg.connect(dsn, autocommit=True) as db:
        result = count_fixture(db, args.method, args.index, args.budget,
                               args.query, args.iterative)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
