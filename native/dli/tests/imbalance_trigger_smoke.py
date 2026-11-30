"""Exercise both occupied-target decisions through the native publication path."""
import json
import os
from pathlib import Path
import sys

import psycopg

from native.dli.experiments.r3_validation import KNOWN_QUERY, configure
from native.dli.experiments.run_native300k import INDEX, scan_names
from native.dli.experiments.run_shift_imbalance import publish_ready


def main(out):
    if not Path(os.environ.get("PGHOST", "")).is_absolute():
        raise ValueError("a private PostgreSQL Unix socket is required")
    with psycopg.connect(autocommit=True) as db, (out/"events.jsonl").open("x") as events, (out/"decisions.jsonl").open("x") as log:
        for sql in ("CREATE EXTENSION vector", "CREATE EXTENSION lmi VERSION '0.4'", "CREATE EXTENSION dli",
                    "CREATE TABLE live(id int PRIMARY KEY, embedding halfvec(8))",
                    """CREATE INDEX temporal_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops)
                       WITH (temporal=true, recycle_postings=true)"""):
            db.execute(sql)
        # Publish a diverse level 2, let reuse absorb a concentrated run,
        # then fill level 1 once more to observe the occupied level-2 trigger.
        for iteration in range(1, 34):
            db.execute("""INSERT INTO live
                SELECT i, CASE WHEN i <= 55000 THEN ARRAY[
                         sin(i*.713),cos(i*.921),sin(i*.271),cos(i*.333),
                         sin(i*.601),cos(i*.181),sin(i*.927),cos(i*.921)]::halfvec
                     ELSE '[1,0.22,0.33,0.49,0.4,0.1,0.65,0.41]'::halfvec END
                FROM generate_series(%s::int,%s::int) i ORDER BY i""",
                (5000*(iteration-1)+1, 5000*iteration))
            publish_ready(db, "trigger", iteration, 2, events, log)
        query = "[0.21,0.091,0.43,0.61,0.28,0.36,0.641,0.421]"
        with db.transaction():
            configure(db, exact=True)
            exact = db.execute(KNOWN_QUERY, (query,)).fetchone()[0]
        with db.transaction():
            configure(db)
            db.execute("SET LOCAL enable_sort=off")
            db.execute("SET LOCAL dli.temporal_budget=2147483647")
            plan = db.execute("EXPLAIN (FORMAT JSON) " + KNOWN_QUERY, (query,)).fetchone()[0]
            assert scan_names(plan) == {("Index Scan", INDEX)}, plan
            assert db.execute(KNOWN_QUERY, (query,)).fetchone()[0] == exact
    decisions = [json.loads(line) for line in (out/"decisions.jsonl").read_text().splitlines()]
    level2 = [d for d in decisions if d["target_level"] == 2 and d["occupied"]]
    assert len(decisions) == 33 and any(d["retrain"] and not d["model_reused"] for d in level2), level2
    assert any(d["model_reused"] for d in level2), level2
    print(json.dumps({"native_agreement":len(decisions), "exact_top30":True,
                      "occupied_level2":level2}, allow_nan=False))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
