"""Configuration and local corpus of one scale-study window."""
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from tools import pg_a13, pg_a13_window as w

DESIGN = json.loads((Path(__file__).resolve().parents[1] / "docs/research/task43/a13/scale100m.json").read_text())
SUMS = "".join(f"{i:064x}  gold-{s}-b{b:02}.json\n" for i, (s, b) in enumerate((s, b) for s in ("val", "test") for b in (0, 5, 10, 15, 20)))


class Window(unittest.TestCase):
    def config(self, arm, window, design=DESIGN, sums=SUMS):
        return w.configure(design, arm, window, "/gold", sums)

    def test_windows_cover_the_stream_and_end_at_an_evaluation(self):
        seen = []
        for name in DESIGN["windows"]:
            for arm in DESIGN["arms"]:
                cfg = self.config(arm, name)
                self.assertIn(cfg["high"] - 1, cfg["eval"])
                self.assertEqual((cfg["arm"], cfg["gold_dir"], len(cfg["gold_sha256"])), (arm, "/gold", 10))
            seen += range(cfg["low"], cfg["high"])
        self.assertEqual(seen, list(range(21)))
        self.assertEqual(pg_a13.count(cfg["stream"], 20), 100_000_000)

    def test_split_of_the_last_window_changes_only_where_it_stops(self):
        split = json.loads((Path(__file__).resolve().parents[1] / "docs/research/task43/a13/scale100m_cli_split.json").read_text())
        self.assertEqual({k: v for k, v in split.items() if k != "windows"}, {k: v for k, v in DESIGN.items() if k != "windows"})
        for name in "abc":
            self.assertEqual(self.config("cli", name, split), self.config("cli", name))
        whole, first, second = self.config("cli", "d"), self.config("cli", "d", split), self.config("cli", "e", split)
        self.assertEqual((first["low"], first["high"], second["low"], second["high"]), (16, 19, 19, 21))
        self.assertEqual(whole, first | {"high": 21})
        self.assertEqual(whole, second | {"low": 16})
        for bad in ({"low": 16, "high": 19}, {"low": 16, "high": 21, "snapshot": True}):
            with self.assertRaises(ValueError):
                self.config("cli", "d", DESIGN | {"windows": DESIGN["windows"] | {"d": bad}})

    def test_exact_answers_cover_the_queries_that_the_arms_use(self):
        self.assertEqual(DESIGN["paths"]["gold_queries_val"], DESIGN["common"]["pilot"]["queries"])
        self.assertEqual(DESIGN["paths"]["gold_queries_test"], DESIGN["common"]["queries"])
        self.assertEqual(DESIGN["paths"]["val"], DESIGN["common"]["pilot"]["file"])

    def test_gap_between_windows_is_refused(self):
        bad = DESIGN | {"windows": DESIGN["windows"] | {"b": {"low": 7, "high": 11}}}
        with self.assertRaises(ValueError):
            self.config("e1", "a", bad)

    def test_missing_exact_answers_are_refused(self):
        with self.assertRaises(ValueError):
            self.config("e1", "a", sums=SUMS.split("\n", 1)[1])

    def test_rows_read(self):
        self.assertEqual(w.rows_read(self.config("e1", "a")), (0, 32_500_000))
        self.assertEqual(w.rows_read(self.config("hnsw", "b")), (32_500_000, 55_000_000))
        self.assertEqual(w.rows_read(self.config("cli", "d")), (0, 100_000_000))

    def test_copy_keeps_positions_and_leaves_holes(self):
        rows = np.random.default_rng(1).random((300, 768)).astype("<f2")
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "a", Path(d) / "b"
            rows.tofile(src)
            digest = w.copy_rows(src, dst, 100, 250)
            local = np.fromfile(dst, "<f2").reshape(-1, 768)
            self.assertEqual(digest, sha256(rows[100:250].tobytes()).hexdigest())
            self.assertEqual(len(local), 250)
            self.assertTrue((local[100:] == rows[100:250]).all() and not local[:100].any())
            with self.assertRaises(ValueError):
                w.copy_rows(src, Path(d) / "c", 0, 301)

    def test_plan_mismatch_is_refused(self):
        cfg = dict(low=0, high=2, stream=dict(first=10, step=5))
        plan = dict(batches=[dict(live_count=10 + 5 * b, live_sha256=pg_a13.live_digest(10 + 5 * b)) for b in range(2)])
        pg_a13.check_plan(cfg, plan)
        plan["batches"][1]["live_sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            pg_a13.check_plan(cfg, plan)


if __name__ == "__main__":
    unittest.main()
