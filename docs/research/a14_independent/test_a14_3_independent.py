import unittest
from pathlib import Path

import a14_3_admit as A
import a14_3_independent as M


class Schedule(unittest.TestCase):
    def test_family(self):
        rows = M.schedule()
        self.assertEqual(len(rows), 16)
        self.assertEqual(len(set(rows)), 16)
        self.assertEqual(sum(1 for x, y, m in rows if y[0] == "HNSW" and m == "latency"), 4)
        self.assertTrue(all(x[1] in (2, 4) for x, _, _ in rows))
        self.assertTrue(hasattr(M.D, "compare") and hasattr(M.D, "load_arm"))


class Admission(unittest.TestCase):
    def test_design_and_dir_parsing(self):
        self.assertEqual(sum(A.EXPECTED.values()), 40)
        e = A.entry_from_dir(Path("/r/a10-3-C-CLI-S2-q250-375-26364138.pbs-m1.metacentrum.cz"))
        self.assertEqual((e["arm"], e["S"], e["queries"], e["job"]), ("C-CLI", 2, "250:375", "26364138.pbs-m1.metacentrum.cz"))
        self.assertEqual(A.span("0:125"), (0, 125))
        with self.assertRaises(ValueError):
            A.span("5:5")


class BatchRanges(unittest.TestCase):
    def test_batch_span_and_coverage(self):
        self.assertEqual(M.batch_span(None), (0, 21))
        self.assertEqual(M.batch_span("17:21"), (17, 21))
        with self.assertRaises(ValueError):
            M.batch_span("0:22")
        a = {"arm": "CLI", "S": 2, "queries": "375:500", "batches": "0:17", "path": "/x/run"}
        b = {"arm": "CLI", "S": 2, "queries": "375:500", "batches": "17:21", "path": "/y/run"}
        cover = lambda batch: [e["path"] for e in (a, b)  # noqa: E731
                               if M.batch_span(e["batches"])[0] <= batch < M.batch_span(e["batches"])[1]]
        self.assertEqual(cover(16), ["/x/run"])
        self.assertEqual(cover(17), ["/y/run"])
        with self.assertRaises(ValueError):  # a batch with no part (and no other query parts) is rejected
            M.load_cli_arm([{**a, "batches": "0:5"}], Path("/nonexistent"))


if __name__ == "__main__":
    unittest.main()
