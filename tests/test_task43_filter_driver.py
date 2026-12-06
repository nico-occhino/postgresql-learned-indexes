from copy import deepcopy
import unittest
from native.dli.experiments.run_filter_100k import validate_config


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
