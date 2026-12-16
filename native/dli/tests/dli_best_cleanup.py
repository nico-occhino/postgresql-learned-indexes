"""The live PostgreSQL cleanup path preserves visibility and reconciles physical work."""
from concurrent.futures import ThreadPoolExecutor
import io
import json
from pathlib import Path
import struct
import sys
import time

import psycopg
from psycopg import sql

from native.dli.experiments.r3_validation import KNOWN_QUERY, configure
from native.dli.experiments.run_dli_best_pilot import (
    EXACT, check_plan, posting_count, reconcile_delete_cleanup,
)
from native.dli.experiments.temporal_quality import traced


def count(db):
    return posting_count(db.execute(
        "SELECT dli_research.temporal_bucket_census('temporal_idx')"
    ).fetchone()[0])


def main(work):
    with psycopg.connect(autocommit=True) as db, psycopg.connect(autocommit=True) as holder:
        for extension in ("vector", "lmi", "dli"):
            db.execute(sql.SQL("CREATE EXTENSION {}").format(sql.Identifier(extension)))
        db.execute(sql.SQL("""
            CREATE FUNCTION hold_heap_audit_pins(regclass,bigint[]) RETURNS void
            AS {}, 'hold_heap_audit_pins' LANGUAGE C STRICT
        """).format(sql.Literal(str(work / "pin.so"))))
        db.execute("CREATE TABLE live(id int PRIMARY KEY, embedding halfvec(3) NOT NULL)")
        db.execute("""CREATE INDEX temporal_idx ON live
                   USING dli(embedding dli_research.dli_halfvec_cosine_ops)
                   WITH (temporal=true, recycle_postings=true, track_live=true)""")
        db.execute("""INSERT INTO live SELECT i, ARRAY[1.0, i/5000.0, (i%97)/100.0]::float8[]::halfvec
                      FROM generate_series(1,5000) i""")
        model = struct.pack("<4s3I24f", b"LMI1", 3, 1, 10, *([0] * 24))
        assert db.execute("SELECT dli_research.compact_temporal('temporal_idx', %s)",
                          (model,)).fetchone()[0]["published"]
        removed = [row[0] for row in db.execute(
            "SELECT id FROM live WHERE ctid < '(1,0)'::tid ORDER BY id LIMIT 5")]
        assert len(removed) == 5
        db.execute("DELETE FROM live WHERE id=ANY(%s)", (removed,))

        with ThreadPoolExecutor(max_workers=1) as pool:
            task = pool.submit(holder.execute, "SELECT hold_heap_audit_pins('live', ARRAY[0]::bigint[])")
            try:
                for _ in range(250):
                    ready = db.execute("SELECT wait_event_type FROM pg_stat_activity WHERE pid=%s",
                                       (holder.info.backend_pid,)).fetchone()
                    if ready and ready[0] == "Extension":
                        break
                    if task.done():
                        task.result()
                    time.sleep(.02)
                else:
                    raise AssertionError("heap pin did not become ready")
                db.execute("VACUUM (INDEX_CLEANUP ON) live")
                assert count(db) == 5000
                unresolved = io.StringIO()
                try:
                    reconcile_delete_cleanup(db, 4995, {"batch": 1, "arm": "best"}, unresolved)
                except ValueError as exc:
                    assert "posting/heap mismatch" in str(exc)
                else:
                    raise AssertionError("an unresolved posting mismatch passed")
                assert json.loads(unresolved.getvalue())["postings_after_cleanup"] == 5000
            finally:
                db.execute("SELECT pg_cancel_backend(%s)", (holder.info.backend_pid,))
                try:
                    task.result(timeout=5)
                except psycopg.errors.QueryCanceled:
                    pass
        assert db.execute("SELECT count(*) FROM live").fetchone()[0] == 4995
        log = io.StringIO()
        reconcile_delete_cleanup(db, 4995, {"batch": 1, "arm": "best"}, log)
        evidence = json.loads(log.getvalue())
        assert evidence["vacuum_retried"] and evidence["vacuum_reports"]
        assert evidence["postings_after_first_vacuum"] == 5000
        assert evidence["postings_after_cleanup"] == 4995
        assert count(db) == 4995
        q = ("[1,0.41,0.51]",)
        with db.transaction():
            configure(db, exact=True)
            gold = [item[0] for item in db.execute(EXACT, q)][:30]
        with db.transaction():
            configure(db)
            db.execute("SET LOCAL enable_sort=off")
            db.execute("SET LOCAL dli.temporal_budget=2000000")
            check_plan(db, KNOWN_QUERY, q, False)
            (ids,), (slots, scored, fallback) = traced(db, KNOWN_QUERY, q)
        assert ids == gold and scored == 4995 and (slots, fallback) == (5000, 0)
        (work / "cleanup.json").write_text(log.getvalue())
        print("PASS: buffer-pin contention retained five deletions; audited cleanup removed them and exact top-30 matched")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
