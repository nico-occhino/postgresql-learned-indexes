from copy import deepcopy
import unittest
from native.dli.experiments.run_filter_100k import coverage_gated, evaluation_window, validate_config


class WindowTests(unittest.TestCase):
    def test_window(self):
        self.assertIsNone(evaluation_window({}, 21))
        self.assertEqual(evaluation_window({"eval_batches": [5, 6, 7]}, 21), [5, 6, 7])
        for bad in ([], [5, 7], [7, 6], [20, 21], [-1, 0], [True]):
            with self.assertRaises(ValueError):
                evaluation_window({"eval_batches": bad}, 21)


class CoverageGateTests(unittest.TestCase):
    def test_gate_scope(self):
        # Amendments of 6 December 2026: exhaustive arms on independent sets only.
        for arm in ("e1", "dli_best", "ivfflat"):
            for s in ("1", "0.3", "0.1", "0.03", "0.01", "0.003"):
                self.assertTrue(coverage_gated(arm, "val_ind_" + s))
            for s in ("0.1", "0.01"):
                self.assertFalse(coverage_gated(arm, "val_cor_" + s))
        self.assertFalse(coverage_gated("hnsw", "val_ind_1"))
        self.assertFalse(coverage_gated("hnsw", "val_cor_0.1"))


class CliConfigTests(unittest.TestCase):
    def test_cli_arms_need_their_grids(self):
        config = {"grids": {"cli": [1000, 2000000], "ccli": [1000, 2000000]}, "ivfflat_lists": 100,
                  "arms": ["cli", "ccli"]}
        validate_config(config)
        config["arms"] = ["cli", "hnsw"]
        with self.assertRaises(ValueError):
            validate_config(config)
        config["arms"], config["grids"]["flat"] = ["cli"], [1]
        with self.assertRaises(ValueError):
            validate_config(config)


class DriverConfigTests(unittest.TestCase):
    def test_explicit_four_arm_grid_required(self):
        config = {"grids": {arm: [1, 2] for arm in ("e1", "dli_best", "hnsw", "ivfflat")},
                  "ivfflat_lists": 16}
        validate_config(config)
        for bad in ([2, 1], [1, 1], [], [True], [80, 2048]):
            broken = deepcopy(config)
            broken["grids"]["hnsw"] = bad
            with self.assertRaises(ValueError):
                validate_config(broken)
        del config["grids"]["dli_best"]
        with self.assertRaises(ValueError):
            validate_config(config)
