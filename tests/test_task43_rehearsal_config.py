"""make_fpg_rehearsal_config.py: approved grids and the "+"-separated set subset (commas are split by qsub/singularity)."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "native/dli/experiments/make_fpg_rehearsal_config.py"


def run(*args):
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "config.json"
        p = subprocess.run([sys.executable, "-I", str(SCRIPT), d, str(out), *args], capture_output=True, text=True)
        return p, (json.loads(out.read_text()) if p.returncode == 0 else None)


class RehearsalConfig(unittest.TestCase):
    def test_plus_separated_sets(self):
        p, c = run("W1", "e1", "val_ind_1+val_cor_0.1")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(c["sets"], ["val_ind_1", "val_cor_0.1"])
        self.assertEqual(c["arms"], ["e1"])
        self.assertEqual(c["workloads"], ["W1"])
        self.assertTrue(c["rehearsal"])
        self.assertNotIn("projection_only", c)

    def test_single_set_and_all_sets(self):
        self.assertEqual(run("W2", "hnsw", "val_ind_0.3")[1]["sets"], ["val_ind_0.3"])
        self.assertNotIn("sets", run("W2", "ivfflat")[1])
        self.assertNotIn("sets", run("W2", "ivfflat", "")[1])

    def test_comma_rejected(self):
        p, c = run("W1", "e1", "val_ind_1,val_cor_0.1")
        self.assertNotEqual(p.returncode, 0)
        self.assertIsNone(c)

    def test_grids(self):
        c = run("W1", "ivfflat")[1]
        self.assertEqual(c["ivfflat_lists"], 100)
        self.assertEqual(c["grids"]["ivfflat"], [1, 2, 4, 8, 16, 32, 64, 100])
        self.assertEqual(c["grids"]["hnsw"], [30, 45, 64, 90, 128, 181, 256, 362, 512, 724, 1000])
        self.assertEqual(c["grids"]["e1"][0], 1000)
        self.assertEqual(c["grids"]["e1"], c["grids"]["dli_best"])

    def test_cli_arms(self):
        c = run("W2", "ccli", "val_ind_0.01")[1]
        self.assertEqual(c["arms"], ["ccli"])
        self.assertEqual(c["grids"]["ccli"], c["grids"]["dli_best"])
        self.assertEqual(c["grids"]["cli"][-1], 2000000)

    def test_invalid_arm(self):
        self.assertNotEqual(run("W1", "flat")[0].returncode, 0)


if __name__ == "__main__":
    unittest.main()
