"""PostgreSQL runner for the pinned Q7 filtering fixture."""
import argparse
from hashlib import sha256
from io import StringIO
import os
from pathlib import Path

import numpy as np
import psycopg

from native.dli.experiments.preflight import plan_nodes
from native.dli.experiments.r3_validation import BUDGETS, configure, copy_rows
from native.dli.experiments.run_native300k import INDEX, compact, scan_names
from native.dli.experiments.temporal_quality import literal, traced, write

ROWS = 60_000
FIRST_ROW = 2_600_000
QUERIES = 32
DIM = 768
PAIR = (
    "c1f24a8d139ea197c87a06c8b3d184f6ab6248081b013ebce5eb6085772ada0d",
    "fb72bd7fa7de94ba87f75b82002e0f332f0e6ef33e8a4b786886d5775ccdb43f",
)
RANKS_SHA = "3f0c875cd0fee5d8e4ff70861a418cd8c57ed7125d6720e58e84facada399ea5"
EXACT = """SELECT id, embedding <=> %s::halfvec AS distance
           FROM live WHERE filter_rank <= %s ORDER BY distance, id LIMIT 31"""
CANDIDATES = """WITH candidates AS MATERIALIZED (
    SELECT id, embedding, filter_rank FROM live
    ORDER BY embedding <=> %s::halfvec LIMIT %s
)
SELECT ARRAY(SELECT id FROM candidates WHERE filter_rank <= %s
             ORDER BY embedding <=> %s::halfvec, id LIMIT 30),
       (SELECT count(*) FROM candidates WHERE filter_rank <= %s)"""


def seed_ranks():
    mask = (1 << 64) - 1

    def key(id_):
        x = (id_ + 20261127 + 0x9E3779B97F4A7C15) & mask
        x = ((x ^ (x >> 30)) * 0xBF58476D1CE4E5B9) & mask
        x = ((x ^ (x >> 27)) * 0x94D049BB133111EB) & mask
        return x ^ (x >> 31), id_

    ids = sorted(range(1, ROWS + 1), key=key)
    ranks = np.empty(ROWS, dtype="<u4")
    ranks[np.array(ids) - 1] = np.arange(1, ROWS + 1)
    if sha256(ranks.tobytes()).hexdigest() != RANKS_SHA:
        raise ValueError("predicate ranks differ from the frozen portable rule")
    return ranks


def fixture_bytes(path):
    arrays = []
    with path.open("rb") as raw:
        raw.seek(FIRST_ROW * DIM * 2)
        for count, digest in zip((ROWS, QUERIES), PAIR, strict=True):
            data = raw.read(count * DIM * 2)
            if sha256(data).hexdigest() != digest:
                raise ValueError("input bytes differ from the fixture spec")
            arrays.append(np.frombuffer(data, dtype="<f2").reshape(count, DIM))
    return arrays


def seal_fixture(db, corpus, ranks):
    for ext in ("vector", "lmi", "dli"):
        db.execute(f"CREATE EXTENSION {ext}")
    db.execute("SET jit=off")
    db.execute("SET max_parallel_workers_per_gather=0")
    db.execute("CREATE TEMP TABLE live(id int,embedding halfvec(768))")
    copy_rows(db, corpus, np.arange(1, ROWS + 1, dtype="<u4"))
    db.execute("ALTER TABLE live RENAME TO source_vectors")
    db.execute("CREATE TEMP TABLE ranks(id int PRIMARY KEY,filter_rank int NOT NULL)")
    with db.cursor().copy("COPY ranks FROM STDIN") as stream:
        for id_, r in enumerate(ranks, 1):
            stream.write_row((id_, int(r)))
    db.execute("CREATE TABLE live(id int PRIMARY KEY,embedding halfvec(768) NOT NULL,filter_rank int NOT NULL)")
    db.execute("""CREATE INDEX temporal_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops)
                  WITH (temporal=true,recycle_postings=true)""")
    for start in range(0, ROWS, 5000):
        inserted = db.execute("""INSERT INTO live SELECT id,embedding,filter_rank
                                 FROM source_vectors JOIN ranks USING (id)
                                 WHERE id > %s AND id <= %s ORDER BY id""", (start, start+5000))
        if inserted.rowcount != 5000:
            raise ValueError("wrong replay block size")
        compact(db, StringIO(), start//5000 + 1, False, 2, export_mode="sample")
    db.execute("VACUUM (INDEX_CLEANUP ON) live")
    db.execute("ANALYZE live")


def measure(db, queries, ranks, output):
    full_checks = 0
    for i, vector in enumerate(queries):
        q = literal(vector)
        for threshold in (60, 600, 6000, 30_000):
            with db.transaction():
                configure(db, exact=True)
                plan = db.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + EXACT, (q, threshold)).fetchone()[0]
                scans = [n for n in plan_nodes(plan[0]["Plan"]) if n["Node Type"] == "Seq Scan"]
                if scan_names(plan) != {("Seq Scan", None)} or len(scans) != 1 or scans[0]["Actual Rows"] != threshold:
                    raise ValueError("exact filter did not enumerate the expected matches")
                gold = db.execute(EXACT, (q, threshold)).fetchall()
            reference = [id_ for id_, _ in gold[:30]]
            if len(gold) != 31 or len(set(reference)) != 30:
                raise ValueError("invalid exact gold")
            evidence = {"query": i, "qualifying": threshold, "gold": reference,
                        "tie": gold[29][1] == gold[30][1], "boundary": [gold[29][1], gold[30][1]]}
            write(output, {**evidence, "budget": "exact", "ids": reference, "underfill": 0,
                           "recall": 1.0, "scored": threshold, "heap_tuples": ROWS, "plan": plan})
            for budget in BUDGETS:
                params = (q, min(budget, ROWS), threshold, q, threshold)
                with db.transaction():
                    configure(db)
                    db.execute("SELECT set_config('dli.temporal_budget',%s,true)", (str(budget),))
                    plan = db.execute("EXPLAIN (FORMAT JSON) " + CANDIDATES, params).fetchone()[0]
                    heap_scans = [(n["Node Type"], n.get("Index Name")) for n in plan_nodes(plan[0]["Plan"])
                                  if n.get("Relation Name") == "live"]
                    if heap_scans != [("Index Scan", INDEX)]:
                        raise ValueError("routed candidates missed the named DLI scan")
                    (ids, reranked), (slots, scored, _) = traced(db, CANDIDATES, params)
                if len(ids) != len(set(ids)) or any(not 1 <= id_ <= ROWS or ranks[id_-1] > threshold for id_ in ids):
                    raise ValueError("invalid filtered ANN result")
                recall = len(set(ids).intersection(reference)) / 30
                if budget == BUDGETS[-1]:
                    if ids != reference or scored != ROWS:
                        raise ValueError("all-candidate filtered rerank disagrees with exact")
                    full_checks += 1
                write(output, {**evidence, "budget": budget, "ids": ids, "underfill": 30-len(ids),
                               "recall": recall, "scored": scored + reranked, "dli_scored": scored,
                               "reranked": reranked, "slots": slots, "fallback_scored": 0, "plan": plan})
    return full_checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if not Path(os.environ.get("PGHOST", "")).is_absolute():
        parser.error("a private PostgreSQL socket is required")
    corpus, queries = fixture_bytes(args.corpus)
    ranks = seed_ranks()
    with psycopg.connect(autocommit=True, prepare_threshold=None) as db, args.output.open("x") as output:
        seal_fixture(db, corpus, ranks)
        print(f"Verified {measure(db, queries, ranks, output)} exhaustive filtered comparisons")


if __name__ == "__main__":
    main()
