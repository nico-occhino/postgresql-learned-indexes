"""Bounded stored-halfvec study of filtered DLI and explicit SQL reranking."""
import argparse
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus",type=Path)
    parser.add_argument("out",type=Path)
    args = parser.parse_args()
    if not Path(os.environ.get("PGHOST","")).is_absolute():
        parser.error("a private PostgreSQL socket is required")
    source = np.memmap(args.corpus,dtype="<f2",mode="r").reshape(-1,DIM)
    corpus = source[2_600_000:2_660_000]
    queries = [literal(q) for q in source[2_660_000:2_660_004]]
    with psycopg.connect(autocommit=True,prepare_threshold=None) as db, args.out.open("x") as out:
        for sql in ("CREATE EXTENSION vector","CREATE EXTENSION lmi","CREATE EXTENSION dli",
                    "SET jit=off","SET max_parallel_workers_per_gather=0",
                    "CREATE TABLE live(id int PRIMARY KEY,embedding halfvec(768))",
                    """CREATE INDEX temporal_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops)
                       WITH (temporal=true,recycle_postings=true,recycle_drained_buffer=true,
                             recycle_buffer_anchors=true,recycle_metadata=true)"""):
            db.execute(sql)
        for start in range(0,ROWS,5000):
            copy_rows(db,corpus,np.arange(start+1,start+5001,dtype="<u4"))
            compact(db,StringIO(),start//5000+1,False,2,export_mode="sample")
        db.execute("ALTER TABLE live ADD COLUMN neighbor_rank int")
        db.execute("""UPDATE live AS dst SET neighbor_rank=ranked.r
                      FROM (SELECT id,row_number() OVER (ORDER BY embedding <=> %s::halfvec,id) AS r FROM live) ranked
                      WHERE dst.id=ranked.id""",(queries[0],))
        db.execute("VACUUM (INDEX_CLEANUP ON) live")
        db.execute("ANALYZE live")
        for selectivity,modulo in ((.1,10),(.01,100),(.001,1000)):
            for family,predicate in (("hash",f"id % {modulo} = 0"),("neighborhood",f"neighbor_rank <= {ROWS//modulo}")):
                eligible = db.execute(f"SELECT count(*) FROM live WHERE {predicate}").fetchone()[0]
                for n,query in enumerate(queries):
                    measure(db,out,query,n,selectivity,predicate,family,eligible)
        prepared(db,out,queries[0])


if __name__ == "__main__":
    main()
