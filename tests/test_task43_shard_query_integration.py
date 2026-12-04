"""Opt-in accounted query tests against a fresh research PostgreSQL instance."""
import os
import unittest

from native.dli.experiments.task43_shard_query import audit_plan, prepare, request

DSN = os.environ.get("TASK43_TEST_DSN")


@unittest.skipUnless(DSN, "TASK43_TEST_DSN must target a fresh disposable research database")
class ShardQueryTest(unittest.TestCase):
    def test_scoped_accounting_and_plan(self):
        import psycopg
        with psycopg.connect(DSN, autocommit=True) as db:
            method = os.environ.get("TASK43_TEST_METHOD", "hnsw")
            self.assertIn(method, ("hnsw", "ivfflat", "dli"))
            db.execute("CREATE EXTENSION vector")
            if method == "dli":
                db.execute("CREATE EXTENSION lmi")
                db.execute("CREATE EXTENSION dli")
            db.execute("""CREATE TABLE live(id int PRIMARY KEY, embedding halfvec(3) NOT NULL,
                          payload_r int NOT NULL, payload_rc int NOT NULL)""")
            db.execute("""INSERT INTO live SELECT i,
                        ARRAY[1.0, i::float8/2000.0, (i%37)::float8/37.0]::halfvec,
                        (i * 37) % 10000, (i * 13) % 100
                        FROM generate_series(1,1000) i""")
            create = {
                "hnsw": "CREATE INDEX t_idx ON live USING hnsw(embedding halfvec_cosine_ops)",
                "ivfflat": "CREATE INDEX t_idx ON live USING ivfflat(embedding halfvec_cosine_ops) WITH (lists=1)",
                "dli": """CREATE INDEX t_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops)
                          WITH (temporal=true)""",
            }
            if method == "dli" and os.environ.get("TASK43_TEST_DLI_BEST") == "1":
                create[method] = create[method].replace(
                    "WITH (temporal=true)", "WITH (temporal=true,track_live=true)")
            db.execute(create[method])
            if method == "dli" and os.environ.get("TASK43_TEST_DLI_BEST") == "1":
                db.execute("SET dli.temporal_consolidate=on")
                db.execute("SET dli.temporal_allocation=proportional")
            db.execute("ANALYZE live")
            prepare(db)
            q = "[1,0.2,0.1]"
            budget = {"hnsw": 80, "ivfflat": 1, "dli": 1000}[method]
            self.assertEqual(audit_plan(db, method, budget, "t_idx", q)["mode"], "ann")
            first = request(db, 0, method, budget, q)
            second = request(db, 0, method, budget, q)
            self.assertEqual(first.reply.rows, second.reply.rows)
            self.assertEqual(first.executor_scored, 30)
            self.assertEqual(first.reply.scored, first.index_scored + 30)
            self.assertEqual(db.execute("SHOW " + {"hnsw": "hnsw.trace_scored", "ivfflat": "ivfflat.trace_scored", "dli": "dli.trace"}[method]).fetchone()[0], "off")
            self.assertGreater(first.reply.server_ns, 0)
            self.assertGreater(first.client_elapsed_ns, 0)
            # Exercise each shared-payload predicate with a separately forced
            # sequential oracle. Index results are not inferred from its plan.
            filter_budget = {"hnsw": 1000, "ivfflat": 1, "dli": 1000}[method]
            rerank = int(os.environ["TASK43_TEST_RERANK_LIMIT"]) if "TASK43_TEST_RERANK_LIMIT" in os.environ else None
            for field, column, threshold in (("r", "payload_r", 10000),
                                              ("r", "payload_r", 5000),
                                              ("r", "payload_r", 1000),
                                              ("r", "payload_r", 100),
                                              ("rc", "payload_rc", 10)):
                with db.transaction():
                    db.execute("SET LOCAL enable_indexscan=off")
                    db.execute("SET LOCAL enable_bitmapscan=off")
                    gold = db.execute(
                        "SELECT id, embedding <=> %s::halfvec AS distance FROM live WHERE "
                        + column + " < %s ORDER BY distance, id LIMIT 30", (q, threshold)
                    ).fetchall()
                self.assertEqual(audit_plan(db, method, filter_budget, "t_idx", q,
                                            (field, threshold), rerank)["mode"], "ann")
                actual = request(db, 0, method, filter_budget, q, (field, threshold), rerank)
                if actual.reply.rows != tuple(gold):
                    with db.transaction():
                        db.execute("SET LOCAL enable_seqscan=off")
                        db.execute("SET LOCAL hnsw.ef_search=1000")
                        broad = db.execute(
                            "SELECT id, embedding <=> %s::halfvec FROM live WHERE "
                            + column + " < %s ORDER BY embedding <=> %s::halfvec LIMIT 1000",
                            (q, threshold, q)).fetchall()
                    wanted = {x[0] for x in gold} - {x[0] for x in actual.reply.rows}
                    print("DIAGNOSTIC", method, field, threshold, "broad_count", len(broad),
                          "missing_gold", sorted(wanted),
                          "missing_ranks", [(row[0], i, row[1]) for i, row in enumerate(broad) if row[0] in wanted],
                          "returned_extra", sorted({x[0] for x in actual.reply.rows} - {x[0] for x in gold}))
                    ids = sorted(wanted | ({x[0] for x in actual.reply.rows} - {x[0] for x in gold}))
                    print("SCORES", db.execute("""SELECT id, cosine_distance(embedding,%s::halfvec),
                              halfvec_negative_inner_product(l2_normalize(embedding), l2_normalize(%s::halfvec))
                              FROM live WHERE id = ANY(%s) ORDER BY id""", (q, q, ids)).fetchall())
                self.assertEqual(actual.reply.rows, tuple(gold), f"method={method} field={field} threshold={threshold}")
                if rerank is None:
                    self.assertEqual(actual.executor_scored, len(gold))
                else:
                    self.assertGreaterEqual(actual.executor_scored, len(gold))
                    self.assertLessEqual(actual.executor_scored, rerank)
            with self.assertRaises(ValueError):
                request(db, 0, method, filter_budget, q, ("unsafe", 10))
        with psycopg.connect(DSN) as not_autocommit:
            with self.assertRaises(ValueError):
                prepare(not_autocommit)


if __name__ == "__main__":
    unittest.main()
