"""make_fpg_primary_config.py: test panels only, '+'-separated sets, batch window, pinned 1M plans."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "native/dli/experiments/make_fpg_primary_config.py"


def run(*args):
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "c.json"
        p = subprocess.run([sys.executable, "-I", str(SCRIPT), d, str(out), *args], capture_output=True, text=True)
        return p, (json.loads(out.read_text()) if p.returncode == 0 else None)


class PrimaryConfig(unittest.TestCase):
    def test_window_and_sets(self):
        p, c = run("W1", "cli", "test_ind_1+test_cor_0.1", "7", "13")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(c["primary"])
        self.assertEqual(c["sets"], ["test_ind_1", "test_cor_0.1"])
        self.assertEqual(c["eval_batches"], list(range(7, 14)))
        self.assertEqual(c["ivfflat_lists"], 316)
        self.assertEqual(c["grids"]["ivfflat"][-1], 316)
        self.assertEqual(c["plans"]["W1"]["sha256"][:8], "11e06ea4")

    def test_timing_1m(self):
        p, c = run("W1", "hnsw", "val", "0", "20")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(c["timing_1m"])
        self.assertNotIn("primary", c)
        self.assertNotIn("sets", c)
        self.assertNotEqual(run("W2", "hnsw", "val", "0", "20")[0].returncode, 0)

    def test_query_range_part(self):
        p, c = run("W1", "hnsw", "test_ind_0.003", "18", "18", "500-1000")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual((c["query_start"], c["query_end"], c["eval_batches"]), (500, 1000, [18]))
        self.assertNotIn("query_start", run("W1", "hnsw", "test_ind_0.003", "18", "18")[1])
        self.assertNotIn("query_start", run("W1", "hnsw", "test_ind_0.003", "18", "18", "")[1])
        for bad in ("500-500", "0-1001", "x"):
            self.assertNotEqual(run("W1", "hnsw", "test_ind_0.003", "18", "18", bad)[0].returncode, 0, bad)
        self.assertNotEqual(run("W1", "hnsw", "val", "0", "20", "0-10")[0].returncode, 0)

    def test_rejects(self):
        for args in (("W1", "e1", "val_ind_1", "0", "20"), ("W1", "e1", "test_ind_1,test_ind_0.3", "0", "20"),
                     ("W1", "e1", "test_ind_1", "5", "4"), ("W1", "e1", "test_ind_1", "0", "21"),
                     ("W3", "e1", "test_ind_1", "0", "1"), ("W1", "flat", "test_ind_1", "0", "1")):
            self.assertNotEqual(run(*args)[0].returncode, 0, args)


if __name__ == "__main__":
    unittest.main()
