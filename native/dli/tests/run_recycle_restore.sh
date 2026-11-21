#!/usr/bin/env bash
# Passed a cleanly stopped 125K research-cluster copy and its previous census.
set -euo pipefail
umask 077
runtime=$(realpath "$1")
python=$(realpath -s "$2")
source=$(realpath "$3")
expected=$(realpath "$4")
work=$(realpath -m "$5")
repo=$(cd -- "$(dirname -- "$0")/../../.." && pwd)
export LD_LIBRARY_PATH="$runtime/usr/lib/x86_64-linux-gnu"
export OPENBLAS_NUM_THREADS=4 OMP_NUM_THREADS=4 PGDATABASE=postgres
export PGHOST="$work/socket" TMPDIR="$work" PYTHONPATH="$repo"
bin="$runtime/usr/lib/postgresql/18/bin"
[[ ! -e "$source/postmaster.pid" && ! -L "$source/pg_wal" ]]
[[ -z $(ls -A "$source/pg_tblspc") ]]
LC_ALL=C "$bin/pg_controldata" "$source" | grep -Eq 'Database cluster state: *shut down$'
mkdir "$work"
mkdir -m 700 "$PGHOST"
cp -a --reflink=auto "$source" "$work/db"
start() { "$bin/pg_ctl" -D "$work/db" -l "$work/server.log" -o "-h '' -k $PGHOST" -w start; }
stop() { "$bin/pg_ctl" -D "$work/db" -m "$1" -w stop; }
trap 'if [[ -e "$work/db/postmaster.pid" ]]; then stop fast; fi' EXIT
start
"$python" - "$work" "$expected" <<'PY'
import hashlib
import json
from pathlib import Path
import sys

import psycopg

from native.dli.experiments.run_native300k import FULL, INDEX, QUERY, compact, scan_names
from native.dli.experiments.temporal_compute_preflight import status


def require(condition, message):
    if not condition:
        raise ValueError(message)


def census(db):
    return db.execute("SELECT dli_research.temporal_page_census('temporal_idx')").fetchone()[0]


def roots(db):
    return db.execute("""
        SELECT recycle_fixture_roots('temporal_idx',root,generation,768)
        FROM dli_research.temporal_generations WHERE index_oid='temporal_idx'::regclass
    """).fetchone()[0]


def fallback_digest(relation, size):
    with relation.open("rb") as stream:
        return hashlib.sha256(stream.read(size)).hexdigest()


def audit(db, rows):
    require(db.execute("SELECT count(*) FROM live").fetchone()[0] == rows, "restored row count")
    query = db.execute("SELECT embedding::text FROM live WHERE id=7491").fetchone()[0]
    with db.transaction():
        for setting in ("indexscan", "indexonlyscan", "bitmapscan"):
            db.execute(f"SET LOCAL enable_{setting}=off")
        exact_plan = db.execute("EXPLAIN (FORMAT JSON) " + QUERY, (query,)).fetchone()[0]
        expected = db.execute(QUERY, (query,)).fetchone()[0]
        db.execute("SET LOCAL enable_seqscan=off")
        db.execute("SET LOCAL enable_indexscan=on")
        db.execute("SELECT set_config('dli.temporal_budget',%s,true)", (str(FULL),))
        plan = db.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + QUERY, (query,)).fetchone()[0]
        actual = db.execute(QUERY, (query,)).fetchone()[0]
        require(scan_names(exact_plan) == {("Seq Scan", None)} and scan_names(plan) == {("Index Scan", INDEX)}
                and actual == expected, "restored index differs from exact")
    return {"ids": actual, "plan": plan}


work, expected = map(Path, sys.argv[1:])
previous = json.loads(expected.read_text())["after"]["census"]
with psycopg.connect("", autocommit=True) as db:
    db.execute("ALTER EXTENSION dli UPDATE TO '0.7'")
    db.execute("""CREATE FUNCTION recycle_fixture_roots(regclass,bigint,bigint,int) RETURNS bigint[]
                  AS '$libdir/vector','dli_test_hierarchy_roots' LANGUAGE C STRICT""")
    initial = census(db)
    require(initial == {**previous, "pending_retired_pages": 0}, "restored page census changed")
    require(initial["unclassified_unreachable_pages"] == 25058 and initial["main_pages"] == 60156,
            "unexpected 125K reference")
    relation = work / "db" / db.execute("SELECT pg_relation_filepath('temporal_idx')").fetchone()[0]
    prefix = (initial["metapage_pages"] + initial["fallback_pages"]) * initial["block_bytes"]
    fallback = fallback_digest(relation, prefix)
    retained = roots(db)
    require(len(retained) == 4 and retained[0] == 1, "expected stable level-two component")
    audit(db, 125000)
    db.execute("ALTER INDEX temporal_idx SET (recycle_postings=true)")
    with (work / "events.jsonl").open("x") as events:
        for step in range(3):
            first = 125000 + 5000 * step
            db.execute("INSERT INTO live SELECT * FROM incoming WHERE id>%s AND id<=%s ORDER BY id", (first, first+5000))
            event = compact(db, events, step + 3, False, 4, export_mode="sample")
            require(event["generation"] == step + 4 and roots(db)[-4:] == retained, "retained level changed")
    require(event["posting_pages_reused"] > 0, "no verified reuse after restoring old format")
    final = census(db)
    require(final["unclassified_unreachable_pages"] >= initial["unclassified_unreachable_pages"]
            and final["fallback_pages"] == initial["fallback_pages"], "recycling consumed old unknown pages")
    query = audit(db, 140000)
    db.execute("CHECKPOINT")
    require(fallback_digest(relation, prefix) == fallback, "fallback bytes changed")
    record = {"before": initial, "after": final, "retained_roots": retained,
              "fallback_sha256": fallback, "rows": 140000, "exact_ordered_ids": query["ids"], "plan": query["plan"]}
    (work / "pre-restart.json").write_text(json.dumps(record, indent=2) + "\n")
PY
stop immediate
start
"$python" - "$work" <<'PY'
import json
from pathlib import Path
import sys
import psycopg
from native.dli.experiments.run_native300k import QUERY

work = Path(sys.argv[1])
record = json.loads((work / "pre-restart.json").read_text())
with psycopg.connect("", autocommit=True) as db:
    assert db.execute("SELECT dli_research.temporal_page_census('temporal_idx')").fetchone()[0] == record["after"]
    db.execute("SET enable_seqscan=off")
    db.execute("SET dli.temporal_budget=2147483647")
    query = db.execute("SELECT embedding::text FROM live WHERE id=7491").fetchone()[0]
    assert db.execute(QUERY, (query,)).fetchone()[0] == record["exact_ordered_ids"]
record["restart"] = "passed"
(work / "validation.json").write_text(json.dumps(record, indent=2) + "\n")
print("PASS: 125K restored, 3 more publications, unchanged retained roots and fallback, exact query and WAL recovery")
PY
