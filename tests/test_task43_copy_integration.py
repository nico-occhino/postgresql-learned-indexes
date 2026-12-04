"""Opt-in binary COPY integration against a fresh disposable database."""
import os
import unittest
import numpy as np
from native.dli.experiments.task43_copy import copy_to_live

DSN = os.environ.get("TASK43_TEST_DSN")


@unittest.skipUnless(DSN, "TASK43_TEST_DSN must target a fresh disposable database")
class CopyIntegrationTests(unittest.TestCase):
    def test_roundtrip_and_bad_row_rolls_back(self):
        import psycopg
        with psycopg.connect(DSN, autocommit=True) as db:
            db.execute("CREATE EXTENSION vector")
            db.execute("""CREATE TABLE live(id int PRIMARY KEY, embedding halfvec(3) NOT NULL,
                          payload_r int NOT NULL, payload_rc int NOT NULL)""")
            vectors = np.array([[1, 2, 3], [4, 5, 6], [7, 8, 9]], dtype="<f2")
            r, rc = np.array([4, 9, 12], dtype="<u2"), np.array([6, 8, 11], dtype="<u2")
            with db.transaction():
                copy_to_live(db, [2, 1], vectors, r, rc)
            rows = db.execute("SELECT id, embedding::text, payload_r, payload_rc FROM live ORDER BY id").fetchall()
            self.assertEqual(rows, [(1, "[1,2,3]", 4, 6), (2, "[4,5,6]", 9, 8)])
            vectors[2] = 0
            with self.assertRaises(ValueError):
                with db.transaction():
                    copy_to_live(db, [3], vectors, r, rc)
            self.assertEqual(db.execute("SELECT count(*) FROM live").fetchone()[0], 2)


if __name__ == "__main__":
    unittest.main()
