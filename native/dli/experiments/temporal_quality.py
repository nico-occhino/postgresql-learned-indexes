"""Query-quality phase for the temporal DLI run, aligned with the Qdrant Emma-path study.

It runs once, after full ingestion, on the final published hierarchy. It records:

* exact SQL top-30 for every evaluation query (PostgreSQL reference, seq scan);
* for every preregistered candidate budget, one timed ordered scan per query
  (randomized query/budget order) and one untimed traced scan that reports the
  physical candidate work ("scored" = Qdrant's ``scored_total``);
* the default planner choice, recorded separately from the forced index path.

Cohorts, gold and budgets are the Qdrant Emma-path ones (PREREGISTRATION.md in
nico-occhino/qdrant research/dli/emma_path): validation rows 900-931, test rows
9000-9255, official SISAP23 top-30 gold (1-based IDs), 10M budgets 10K-640K.
The cohort files are checked against the hashes in the quality manifest.
"""
import hashlib
import json
from pathlib import Path
import random
import re
import time

import numpy as np

from native.dli.experiments.run_native300k import INDEX, QUERY, scan_names

TRACE = re.compile(r"posting_slots=(\d+) scored=(\d+) fallbacks=(\d+)")
MEASURE_FUNCTION = """CREATE OR REPLACE FUNCTION measure_temporal(q halfvec) RETURNS TABLE(ms float8, ids int[])
LANGUAGE plpgsql AS $$
DECLARE started timestamptz := clock_timestamp();
BEGIN
  EXECUTE 'SELECT ARRAY(SELECT id FROM live ORDER BY embedding <=> $1 LIMIT 30)' INTO ids USING q;
  ms := extract(epoch FROM clock_timestamp()-started)*1000;
  RETURN NEXT;
END $$"""


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_manifest(directory):
    """Read and hash-check the quality inputs. Returns (manifest, cohorts)."""
    directory = Path(directory)
    manifest = json.loads((directory / "quality_manifest.json").read_text())
    for name, digest in manifest["sha256"].items():
        if sha256(directory / name) != digest:
            raise ValueError(f"quality input {name} does not match its manifest hash")
    cohorts = {}
    for cohort in manifest["cohorts"]:
        first, end = cohort["rows"]
        q = np.fromfile(directory / cohort["queries"], "<f4").reshape(-1, manifest["dimensions"])
        if len(q) != end - first:
            raise ValueError(f"cohort {cohort['set']} has {len(q)} rows, expected {end - first}")
        gold = None
        if cohort.get("gold"):
            gold = np.fromfile(directory / cohort["gold"], "<u8").reshape(len(q), -1)
        cohorts[cohort["set"]] = {"first_row": first, "queries": q, "gold": gold}
    warm = np.fromfile(directory / manifest["warmup"]["queries"], "<f4").reshape(-1, manifest["dimensions"])
    return manifest, cohorts, warm


def literal(vector):
    # float32 text with round-trip precision; the server casts it to halfvec,
    # as the static PostgreSQL campaigns did for their Float32 query source.
    return "[" + ",".join(repr(float(x)) for x in vector) + "]"


def traced(db, statement, params):
    notices = []

    def capture(diagnostic):
        match = TRACE.search(diagnostic.message_primary or "")
        if match:
            notices.append([int(v) for v in match.groups()])

    db.add_notice_handler(capture)
    try:
        db.execute("SET LOCAL dli.trace=on")
        result = db.execute(statement, params).fetchone()
        db.execute("SET LOCAL dli.trace=off")
    finally:
        db.remove_notice_handler(capture)
    if len(notices) != 1 or notices[0][2] != 0:
        raise ValueError(f"missing or unexpected temporal candidate accounting: {notices}")
    return result, notices[0]


def write(stream, row):
    stream.write(json.dumps(row, allow_nan=False) + "\n")
    stream.flush()


def measure_quality(db, inputs, out, rows, buffered_rows, *, budgets=None, seed=20261122, log=print):
    """Run the preregistered quality phase. Writes quality-*.jsonl into ``out``."""
    manifest, cohorts, warm = load_manifest(inputs)
    budgets = list(budgets or manifest["budgets"])
    if db.execute("SELECT count(*) FROM live").fetchone()[0] != rows:
        raise ValueError("quality phase expects the complete ingested table")
    db.execute(MEASURE_FUNCTION)
    db.execute("ANALYZE live")
    qtext = {(s, i): literal(v) for s, c in cohorts.items() for i, v in enumerate(c["queries"])}
    warmup = [literal(v) for v in warm]
    files = {name: (Path(out) / f"quality-{name}.jsonl").open("x")
             for name in ("exact", "timed", "work", "plans")}
    started = time.perf_counter()
    try:
        # Default planner decision, recorded without forcing anything.
        with db.transaction():
            first = qtext[next(iter(qtext))]
            plan = db.execute("EXPLAIN (FORMAT JSON) " + QUERY, (first,)).fetchone()[0]
            write(files["plans"], {"kind": "default_planner", "scans": sorted(map(list, scan_names(plan))),
                                   "plan": plan})

        # Exact SQL reference: sequential scan, ordered by the same operator.
        t0 = time.perf_counter()
        with db.transaction():
            for setting in ("enable_indexscan", "enable_bitmapscan", "enable_indexonlyscan"):
                db.execute(f"SET LOCAL {setting}=off")
            plan = db.execute("EXPLAIN (FORMAT JSON) " + QUERY, (first,)).fetchone()[0]
            if scan_names(plan) != {("Seq Scan", None)}:
                raise ValueError("exact reference plan is not a sequential scan")
            write(files["plans"], {"kind": "exact", "plan": plan})
            for (s, i), q in qtext.items():
                ms, ids = db.execute("SELECT * FROM measure_temporal(%s::halfvec)", (q,)).fetchone()
                write(files["exact"], {"set": s, "query": i, "row": cohorts[s]["first_row"] + i, "ids": ids, "ms": ms})
        log(f"quality: exact reference for {len(qtext)} queries in {time.perf_counter() - t0:.0f}s")

        # Forced named index path. Timed and traced executions are separate so
        # NOTICE handling never enters the latency measurement.
        with db.transaction():
            db.execute("SET LOCAL enable_seqscan=off")
            for budget in budgets:
                db.execute("SELECT set_config('dli.temporal_budget',%s,true)", (str(budget),))
                plan, trace = traced(db, "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + QUERY, (first,))
                plan = plan[0]
                if scan_names(plan) != {("Index Scan", INDEX)}:
                    raise ValueError(f"budget {budget} did not use the temporal index")
                write(files["plans"], {"kind": "temporal", "budget": budget, "plan": plan, "trace": trace})
                for (s, i), q in qtext.items():
                    (ids,), (slots, scored, _) = traced(db, QUERY, (q,))
                    if len(ids) != 30 or len(set(ids)) != 30 or min(ids) < 1 or max(ids) > rows:
                        raise ValueError(f"invalid result for {s}/{i} at budget {budget}")
                    if scored < min(budget, rows):
                        raise ValueError(f"budget {budget} scored only {scored} candidates")
                    write(files["work"], {"set": s, "query": i, "budget": budget, "posting_slots": slots,
                                          "scored_total": scored, "plain_scored_upper_bound": min(buffered_rows, scored),
                                          "ids": ids})
            log(f"quality: work traces finished at {time.perf_counter() - started:.0f}s")
            # Budgets in a seeded random order; queries shuffled within each
            # budget block after its own warm-up. This avoids a monotone cache
            # trend across budgets without re-warming before every query.
            rng = random.Random(seed)
            block_order = budgets[:]
            rng.shuffle(block_order)
            for budget in block_order:
                db.execute("SELECT set_config('dli.temporal_budget',%s,true)", (str(budget),))
                for probe in warmup:
                    db.execute(QUERY, (probe,)).fetchone()
                keys = list(qtext)
                rng.shuffle(keys)
                for s, i in keys:
                    ms, ids = db.execute("SELECT * FROM measure_temporal(%s::halfvec)", (qtext[s, i],)).fetchone()
                    write(files["timed"], {"set": s, "query": i, "budget": budget, "ms": ms, "ids": ids})
    finally:
        for f in files.values():
            f.close()
    log(f"quality: finished in {time.perf_counter() - started:.0f}s")
    return {"quality_inputs_manifest_sha256": sha256(Path(inputs) / "quality_manifest.json"),
            "quality_budgets": budgets, "quality_queries": len(qtext), "quality_seed": seed,
            "quality_seconds": time.perf_counter() - started}
