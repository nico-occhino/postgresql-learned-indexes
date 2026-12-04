import tempfile
import unittest
from pathlib import Path

from native.dli.experiments.hnsw_query_counter_overlay import apply, once


class OverlayTests(unittest.TestCase):
    def test_exactly_one_match_required(self):
        self.assertEqual(once("abc", "b", "B"), "aBc")
        for text in ("abc", "bcb"):
            with self.assertRaises(ValueError):
                once(text, "z" if text == "abc" else "b", "x")

    def test_unknown_source_fails_before_writes(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "src"
            src.mkdir()
            for n in ("hnsw.h", "hnsw.c", "hnswscan.c", "hnswutils.c"):
                (src / n).write_text("untrusted")
            with self.assertRaises(ValueError):
                apply(d)
            self.assertTrue(all(x.read_text() == "untrusted" for x in src.iterdir()))


if __name__ == "__main__":
    unittest.main()
