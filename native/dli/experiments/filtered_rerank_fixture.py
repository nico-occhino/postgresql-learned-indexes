"""Bounded stored-halfvec study of filtered DLI and explicit SQL reranking."""
import argparse
from math import ceil
from io import StringIO
import os
import time
from pathlib import Path

import numpy as np
import psycopg

from native.dli.experiments.r3_validation import DIM, configure, copy_rows
from native.dli.experiments.run_native300k import INDEX, compact, scan_names
from native.dli.experiments.temporal_quality import literal, traced, write
from native.dli.experiments.preflight import plan_nodes

K = 30
CAP = 300
ROWS = 60_000


def statements(predicate, cap):
    predicate = predicate.replace("%", "%%")
    exact = f"""SELECT ARRAY(SELECT id FROM live WHERE {predicate}
                            ORDER BY embedding <=> %s::halfvec,id LIMIT 30)"""
    current = f"""SELECT ARRAY(SELECT id FROM live WHERE {predicate}
                              ORDER BY embedding <=> %s::halfvec LIMIT 30)"""
    staged = f"""WITH candidates AS MATERIALIZED (
        SELECT id,neighbor_rank,embedding FROM live ORDER BY embedding <=> %s::halfvec LIMIT {cap}
    ) SELECT ARRAY(SELECT id FROM candidates),
             ARRAY(SELECT id FROM candidates WHERE {predicate} ORDER BY embedding <=> %s::halfvec,id LIMIT 30)"""
    return exact, current, staged


def measure(db, out, query, number, selectivity, predicate, family, eligible):
    exact, current, staged = statements(predicate,CAP)
    with db.transaction():
        configure(db, exact=True)
        plan = db.execute("EXPLAIN (FORMAT JSON) " + exact, (query,)).fetchone()[0]
        if scan_names(plan) != {("Seq Scan",None)}:
            raise ValueError("filtered exact used a non-sequential reference")
        (gold,) = db.execute(exact,(query,)).fetchone()
    if len(gold) != min(K,eligible):
        raise ValueError("incorrect exact eligible count")
    for budget in (3500, 20_000):
        with db.transaction():
            configure(db)
            db.execute("SELECT set_config('dli.temporal_budget',%s,true)", (str(budget),))
            for name,stmt,params in (("ordered",current,(query,)),("materialized",staged,(query,query))):
                configure(db)
                plan = db.execute("EXPLAIN (FORMAT JSON) " + stmt,params).fetchone()[0]
                if ("Index Scan",INDEX) not in scan_names(plan):
                    raise ValueError("filtered candidate path did not use the DLI index")
                result, (slots,scored,_) = traced(db,stmt,params)
                ids = result[-1]
                candidates = result[0] if name=="materialized" else None
                if candidates is not None and not set(ids) <= set(candidates):
                    raise ValueError("reranking returned an ID absent from the candidate set")
                if name == "materialized" and ids:
                    (check,) = db.execute("""SELECT array_agg(id ORDER BY embedding <=> %s::halfvec,id)
                                             FROM live WHERE id=ANY(%s)""", (query,ids)).fetchone()
                    if check != ids:
                        raise ValueError("reranking did not preserve SQL order")
                hits = len(set(ids) & set(gold))
                fallback = None
                if len(ids) < len(gold):
                    configure(db, exact=True)
                    started = time.perf_counter()
                    (exact_ids,) = db.execute(exact, (query,)).fetchone()
                    elapsed = time.perf_counter() - started
                    exact_plan = db.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + exact, (query,)).fetchone()[0]
                    scans = [node for node in plan_nodes(exact_plan[0]["Plan"]) if node["Node Type"] == "Seq Scan"]
                    if exact_ids != gold or len(scans) != 1 or scans[0]["Actual Rows"] != eligible:
                        raise ValueError("fallback did not match exact filtered work and IDs")
                    fallback = {"ids":exact_ids, "additional_scored":eligible, "wall_s":elapsed, "plan":exact_plan}
                write(out, {"query":number, "family":family, "selectivity":selectivity, "eligible":eligible,
                            "budget":budget,"mode":name,"ids":ids,"gold":gold,"plan":plan,"underfill":len(gold)-len(ids),
                            "recall":hits/len(gold),"scored":scored,"slots":slots,"candidates":candidates,
                            "candidate_coverage":len(set(candidates)&set(gold))/len(gold) if candidates is not None else None,
                            "fallback":fallback})


def prepared(db, out, query):
    _, _, staged = statements("id % 100 = 0",CAP)
    statement = staged.replace("%s","$1").replace("%%","%")
    for mode in ("force_custom_plan","force_generic_plan"):
        db.execute(f"SET plan_cache_mode={mode}")
        db.execute("PREPARE fixture(halfvec) AS " + statement)
        for budget in (3500,200_000):
            db.execute("SELECT set_config('dli.temporal_budget',%s,false)", (str(budget),))
            plan = db.execute(f"EXPLAIN (FORMAT JSON) EXECUTE fixture('{query}')").fetchone()[0]
            write(out, {"cache_mode":mode,"budget":budget,"plan":plan})
        db.execute("DEALLOCATE fixture")
    db.execute("RESET plan_cache_mode")


# The AM routes whole posting lists. A request can cross this cumulative
# threshold once, so keep the actual work and overshoot in the evidence.
WORK_LIMIT = 20_000
BUDGETS = (300, 1_000, 3_500, 7_000, 14_000)


def candidate_pass(db, query, predicate, cap, budget):
    predicate = predicate.replace("%", "%%")
    sql = f"""WITH candidates AS MATERIALIZED (
        SELECT id,neighbor_rank,embedding FROM live
        ORDER BY embedding <=> %s::halfvec LIMIT {cap}
    ) SELECT ARRAY(SELECT id FROM candidates WHERE {predicate}
                   ORDER BY embedding <=> %s::halfvec,id LIMIT {K}),
             (SELECT count(*) FROM candidates WHERE {predicate}),
             (SELECT count(*) FROM candidates)"""
    with db.transaction():
        configure(db)
        db.execute("SELECT set_config('dli.temporal_budget',%s,true)", (str(budget),))
        plan = db.execute("EXPLAIN (FORMAT JSON) " + sql, (query, query)).fetchone()[0]
        # The outer statement also scans the CTE repeatedly. Inspect the
        # heap-access node specifically, so it cannot hide a sequential path.
        heap_scans = [(node["Node Type"], node.get("Index Name"))
                      for node in plan_nodes(plan[0]["Plan"])
                      if node.get("Relation Name") == "live"]
        if heap_scans != [("Index Scan", INDEX)]:
            raise ValueError(f"unexpected scan for materialized candidates: {heap_scans}")
        (ids, reranked, candidates), (slots, scored, _) = traced(db, sql, (query, query))
    if len(ids) != min(K, reranked) or reranked > candidates or len(ids) != len(set(ids)):
        raise ValueError("invalid rerank or candidate accounting")
    return ids, {"cap": cap, "budget": budget, "slots": slots, "scored": scored,
                 "reranked": reranked, "returned_candidates": candidates, "plan": plan}


def compare_strategies(db, out, query, number, selectivity, predicate, family, eligible):
    exact, _, _ = statements(predicate, CAP)
    with db.transaction():
        configure(db, exact=True)
        plan = db.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + exact, (query,)).fetchone()[0]
        scans = [node for node in plan_nodes(plan[0]["Plan"]) if node["Node Type"] == "Seq Scan"]
        (gold,) = db.execute(exact, (query,)).fetchone()
    if scan_names(plan) != {("Seq Scan", None)} or len(scans) != 1 or scans[0]["Actual Rows"] != eligible:
        raise ValueError("exact control did not scan the expected qualifying rows")
    if len(gold) != min(K, eligible) or len(gold) != len(set(gold)):
        raise ValueError("exact control returned invalid top-k")
    for mode in ("scaled_cap", "iterative", "exact_at_1pct"):
        passes = []
        work = 0
        primary_exact = mode == "exact_at_1pct" and selectivity <= .01
        if primary_exact:
            ids, work = gold, eligible
        elif mode == "iterative":
            # Each pass reopens the scan. Count all rescored vectors and
            # reranks, including overlap with earlier prefixes.
            for requested in BUDGETS:
                remaining = WORK_LIMIT - work
                if remaining <= 0:
                    break
                budget = min(remaining, requested)
                ids, details = candidate_pass(db, query, predicate, budget, budget)
                passes.append(details)
                work += details["scored"] + details["reranked"]
                if len(ids) == K or budget < requested:
                    break
        else:
            cap = ceil(K / selectivity)
            ids, details = candidate_pass(db, query, predicate, cap, max(3500, cap))
            work = details["scored"] + details["reranked"]
            passes.append(details)
        underfill = len(gold) - len(ids)
        if underfill:
            with db.transaction():
                configure(db, exact=True)
                (recovered,) = db.execute(exact, (query,)).fetchone()
            if recovered != gold:
                raise ValueError("an underfilled result could not be recovered by exact fallback")
        write(out, {"type": "comparison", "mode": mode, "query": number, "family": family,
                    "selectivity": selectivity, "eligible": eligible, "ids": ids, "gold": gold,
                    "recall": len(set(ids) & set(gold)) / len(gold), "underfill": underfill,
                    "primary_exact": primary_exact, "passed": passes, "primary_work": work,
                    "fallback": bool(underfill), "fallback_additional_scored": eligible if underfill else 0,
                    "work_limit_overshoot": max(0, work - WORK_LIMIT) if mode == "iterative" else None,
                    "exact_heap_tuples": eligible + scans[0].get("Rows Removed by Filter", 0),
                    "exact_plan": plan})


def prepared_selectivity(db, out, query):
    # The estimate policy is explicit in Python above. Capture whether the
    # stock planner can distinguish the predicate under custom/generic plans.
    for mode in ("force_custom_plan", "force_generic_plan"):
        with db.transaction():
            db.execute(f"SET LOCAL plan_cache_mode={mode}")
            db.execute("SET LOCAL dli.temporal_budget=3500")
            db.execute("""PREPARE selectivity_fixture(halfvec,int) AS
                       SELECT id FROM live WHERE neighbor_rank <= $2
                       ORDER BY embedding <=> $1 LIMIT 30""")
            try:
                for selectivity in (.001, .01, .1, .5):
                    sql = f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) EXECUTE selectivity_fixture('{query}',{int(ROWS*selectivity)})"
                    plan = db.execute(sql).fetchone()[0]
                    write(out, {"type": "prepared", "mode": mode, "selectivity": selectivity, "plan": plan})
            finally:
                db.execute("DEALLOCATE selectivity_fixture")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("--compare-strategies", action="store_true")
    args = parser.parse_args()
    if not Path(os.environ.get("PGHOST","")).is_absolute():
        parser.error("a private PostgreSQL socket is required")
    source = np.memmap(args.corpus,dtype="<f2",mode="r").reshape(-1,DIM)
    corpus = source[2_600_000:2_660_000]
    queries = [literal(q) for q in source[2_660_000:2_660_004]]
    with psycopg.connect(autocommit=True,prepare_threshold=None) as db, args.out.open("x") as out:
        for sql in ("CREATE EXTENSION vector","CREATE EXTENSION lmi","CREATE EXTENSION dli",
                    "SET jit=off","SET max_parallel_workers_per_gather=0",
                    "CREATE TEMP TABLE live(id int,embedding halfvec(768))"):
            db.execute(sql)
        copy_rows(db, corpus, np.arange(1, ROWS + 1, dtype="<u4"))
        db.execute("ALTER TABLE live RENAME TO rank_source")
        # Freeze the correlated predicate before loading the indexed table.
        # Updating rank after creating the index can put replacement TIDs
        # into the DLI buffer and turn a routing test into a buffered scan.
        db.execute("""CREATE TEMP TABLE ranked AS
                      SELECT id,embedding,row_number() OVER (
                          ORDER BY embedding <=> %s::halfvec,id)::int AS neighbor_rank
                      FROM rank_source""", (queries[0],))
        db.execute("CREATE UNIQUE INDEX ON ranked(id)")
        db.execute("CREATE TABLE live(id int PRIMARY KEY,embedding halfvec(768),neighbor_rank int NOT NULL)")
        db.execute("""CREATE INDEX temporal_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops)
                       WITH (temporal=true,recycle_postings=true,recycle_drained_buffer=true,
                             recycle_buffer_anchors=true,recycle_metadata=true)""")
        for start in range(0, ROWS, 5000):
            loaded = db.execute("""INSERT INTO live SELECT id,embedding,neighbor_rank
                                   FROM ranked WHERE id > %s AND id <= %s ORDER BY id""",
                                (start, start + 5000))
            if loaded.rowcount != 5000:
                raise ValueError("fixture load diverged from the pinned 5K batches")
            compact(db, StringIO(), start // 5000 + 1, False, 2, export_mode="sample")
        db.execute("VACUUM (INDEX_CLEANUP ON) live")
        db.execute("ANALYZE live")
        levels = ((.1, 10), (.01, 100), (.001, 1000))
        if args.compare_strategies:
            levels += ((.5, 2),)
        for selectivity, modulo in levels:
            for family, predicate in (("hash", f"id % {modulo} = 0"),
                                      ("neighborhood", f"neighbor_rank <= {ROWS//modulo}")):
                eligible = db.execute(f"SELECT count(*) FROM live WHERE {predicate}").fetchone()[0]
                if eligible != ROWS // modulo:
                    raise ValueError(f"{family} at {selectivity}: expected {ROWS//modulo} qualifying rows, found {eligible}")
                for n, query in enumerate(queries):
                    evaluator = compare_strategies if args.compare_strategies else measure
                    evaluator(db, out, query, n, selectivity, predicate, family, eligible)
        if args.compare_strategies:
            prepared_selectivity(db, out, queries[0])
        else:
            prepared(db, out, queries[0])


if __name__ == "__main__":
    main()
