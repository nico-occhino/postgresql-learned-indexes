"""Exploratory warm server-side timing over the frozen Q7 rows and queries."""
import argparse
import os
from pathlib import Path
import random

from native.dli.experiments.preflight import plan_nodes
from native.dli.experiments.r3_validation import configure
from native.dli.experiments.run_native300k import INDEX
from native.dli.experiments.run_shared_filter_fixture import ROWS, fixture_bytes, seal_fixture, seed_ranks
from native.dli.experiments.temporal_quality import literal, traced, write

import numpy as np
import psycopg

THRESHOLDS = (6_000, 12_000, 18_000, 30_000)
BUDGETS = (7_000, 10_000, 14_000, 20_000, 28_000, 40_000, 80_000)
TARGETS = (.90, 1.0)
SEED = 20261127
REPEATS = 3

EXACT = """SELECT ARRAY(SELECT id FROM live WHERE filter_rank <= $3
                        ORDER BY embedding <=> $1, id LIMIT 30)"""
ROUTED = """WITH candidates AS MATERIALIZED (
    SELECT id, embedding, filter_rank FROM live ORDER BY embedding <=> $1 LIMIT $2
) SELECT ARRAY(SELECT id FROM candidates WHERE filter_rank <= $3
               ORDER BY embedding <=> $1, id LIMIT 30)"""
QUALITY = """WITH candidates AS MATERIALIZED (
    SELECT id, embedding, filter_rank FROM live
    ORDER BY embedding <=> %s::halfvec LIMIT %s
) SELECT ARRAY(SELECT id FROM candidates WHERE filter_rank <= %s
               ORDER BY embedding <=> %s::halfvec, id LIMIT 30),
         (SELECT count(*) FROM candidates WHERE filter_rank <= %s)"""
EXACT_PARAM = """SELECT ARRAY(SELECT id FROM live WHERE filter_rank <= %s
                              ORDER BY embedding <=> %s::halfvec, id LIMIT 30)"""
TIMER = """CREATE FUNCTION pg_temp.filter_latency(stmt text, q halfvec, cap int, threshold int)
RETURNS TABLE(ms float8, ids int[]) LANGUAGE plpgsql AS $$
DECLARE start_time timestamptz := clock_timestamp();
BEGIN
    EXECUTE stmt INTO ids USING q, cap, threshold;
    ms := extract(epoch FROM clock_timestamp() - start_time) * 1000;
    RETURN NEXT;
END $$"""


def select_path(db, budget):
    configure(db, exact=budget is None)
    if budget is not None:
        db.execute("SELECT set_config('dli.temporal_budget',%s,true)", (str(budget),))


def check_plan(db, sql, params, budget):
    plan = db.execute("EXPLAIN (FORMAT JSON) " + sql, params).fetchone()[0]
    scans = [(node["Node Type"], node.get("Index Name"))
             for node in plan_nodes(plan[0]["Plan"]) if node.get("Relation Name") == "live"]
    expected = [("Seq Scan", None)] if budget is None else [("Index Scan", INDEX)]
    if scans != expected:
        raise ValueError(f"unexpected filtered execution path: {scans}")
    return plan


def screen(db, queries, ranks, threshold, out):
    with db.transaction():
        select_path(db, None)
        exact_plan = check_plan(db, EXACT_PARAM, (threshold, queries[0]), None)
        gold = [db.execute(EXACT_PARAM, (threshold, q)).fetchone()[0] for q in queries]
    if any(len(ids) != 30 or len(set(ids)) != 30 for ids in gold):
        raise ValueError("invalid exact reference")
    write(out, {"kind": "exact_plan", "qualifying": threshold, "plan": exact_plan, "gold": gold})
    point_results = {None: gold}
    target_choices = {}
    for budget in BUDGETS:
        scores, answers = [], []
        cap = min(ROWS, budget)
        with db.transaction():
            select_path(db, budget)
            plan = check_plan(db, QUALITY, (queries[0], cap, threshold, queries[0], threshold), budget)
            for q, exact in zip(queries, gold, strict=True):
                (ids, reranked), (slots, scored, _) = traced(db, QUALITY, (q, cap, threshold, q, threshold))
                if len(ids) != len(set(ids)) or any(not 1 <= i <= ROWS or ranks[i-1] > threshold for i in ids):
                    raise ValueError("invalid routed candidate result")
                answers.append(ids)
                scores.append({"recall": len(set(ids) & set(exact)) / 30, "underfill": 30-len(ids),
                               "scores": scored+reranked, "slots": slots})
        point_results[budget] = answers
        recall = sum(row["recall"] for row in scores) / len(scores)
        write(out, {"kind": "screen", "qualifying": threshold, "budget": budget, "plan": plan,
                    "mean_recall": recall, "query_results": scores})
        for target in TARGETS:
            if recall >= target and target not in target_choices:
                target_choices[target] = budget
        if len(target_choices) == len(TARGETS):
            break
    return point_results, target_choices


def timings(db, queries, threshold, answers, choices, out):
    arms = [None, *sorted(set(choices.values()))]
    write(out, {"kind": "choices", "qualifying": threshold, "targets": choices})
    rng = random.Random(SEED + threshold)
    base_order = [(i, budget) for i in range(len(queries)) for budget in arms]
    for repeat in range(REPEATS + 1):
        order = base_order.copy()
        rng.shuffle(order)
        for i, budget in order:
            with db.transaction():
                select_path(db, budget)
                ms, ids = db.execute("SELECT * FROM pg_temp.filter_latency(%s,%s::halfvec,%s,%s)",
                    (EXACT if budget is None else ROUTED, queries[i], min(ROWS, budget or ROWS), threshold)).fetchone()
            if ids != answers[budget][i] or not np.isfinite(ms) or ms < 0:
                raise ValueError("warm execution changed the screened result")
            write(out, {"kind": "warmup" if repeat == 0 else "timed", "qualifying": threshold,
                        "query": i, "budget": budget, "repeat": repeat, "server_ms": ms})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if not Path(os.environ.get("PGHOST", "")).is_absolute():
        parser.error("a private PostgreSQL socket is required")
    corpus, raw_queries = fixture_bytes(args.corpus)
    queries = [literal(q) for q in raw_queries]
    ranks = seed_ranks()
    with psycopg.connect(autocommit=True, prepare_threshold=None) as db, args.output.open("x") as out:
        seal_fixture(db, corpus, ranks)
        db.execute(TIMER)
        for threshold in THRESHOLDS:
            answers, choices = screen(db, queries, ranks, threshold, out)
            timings(db, queries, threshold, answers, choices, out)
            print(f"Finished selectivity {threshold/ROWS:.0%}", flush=True)


if __name__ == "__main__":
    main()
