"""Protect frozen W3 archive coverage across a scheduling-only amendment."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from native.cli.experiments.replication_contract import execution_windows


class ExecutionWindowTests(unittest.TestCase):
    def test_preserves_first_window_and_rejects_gaps_or_crossing(self):
        original = [[0, 8, 23], [9, 13, 22], [14, 18, 23], [19, 19, 8]]
        with tempfile.TemporaryDirectory() as directory:
            option_file = Path(directory) / "options.json"
            option_file.write_text("{}")
            spec = {"option": "A", "workload": "W3", "seed": 20261201,
                    "options_sha256": hashlib.sha256(option_file.read_bytes()).hexdigest()}
            amendment = option_file.with_name("CLI_PG_W3_EXECUTION_WINDOWS.json")
            good = [[0, 8, 23], [9, 11, 19], [12, 13, 14], [14, 18, 20], [19, 19, 8]]
            for windows in (good, [[0, 8, 23], [9, 14, 19], [15, 19, 20]],
                            [[0, 8, 23], [10, 13, 14], [14, 18, 22], [19, 19, 8]]):
                spec["arms"] = {"CLI": {"windows": windows}}
                amendment.write_text(json.dumps(spec))
                if windows is good:
                    self.assertEqual(execution_windows(option_file, "A", "W3", "CLI", original), good)
                else:
                    with self.assertRaisesRegex(ValueError, "partition"):
                        execution_windows(option_file, "A", "W3", "CLI", original)
