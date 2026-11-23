import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from native.dli.experiments.r3_validation import effort_grid, first_crossing, id_digest, load_plan, paired_batch_difference


class R3ValidationTests(unittest.TestCase):
    def test_ivfflat_effort_matches_fixture_or_pilot_size(self):
        self.assertEqual(effort_grid("ivfflat", 60000), ("ivfflat.probes", (1, 2, 4, 8)))
        self.assertEqual(effort_grid("ivfflat", 1000000), ("ivfflat.probes", (1, 2, 4, 8, 16, 32, 64)))

    def test_first_crossing(self):
        self.assertAlmostEqual(first_crossing([.7, .95, .94], [100, 200, 300])[0], 180)
        self.assertEqual(first_crossing([.9, .93], [100, 200]), (100, "ok"))
        self.assertEqual(first_crossing([.92, .95], [100, 200]), (None, "below_range"))
        self.assertEqual(first_crossing([.7, .8], [100, 200]), (None, "not_reached"))

    def test_paired_batch_bootstrap_uses_equal_batch_weights(self):
        point, ci = paired_batch_difference([[.5, .5], [1]], [[.25, .25], [.5]])
        self.assertEqual((point, ci), (.375, [.375, .375]))
        with self.assertRaisesRegex(ValueError, "unpaired queries"):
            paired_batch_difference([[1]], [[1, 2]])

    def test_manifest_paths_may_differ_but_payload_and_ledger_must_match(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = b"sample"
            (root / "batch.bin").write_bytes(data)
            manifest = dict(scenario="shift", rows=100, seed=1, batches=[{"index": 0}],
                            meta={}, gold_rule="test", corpus="/new/path",
                            files={"batch.bin": hashlib.sha256(data).hexdigest()})
            (root / "plan.json").write_text(json.dumps(manifest))
            reference = root / "reference.json"
            reference.write_text(json.dumps(dict(manifest, corpus="/old/path")))
            self.assertEqual(load_plan(root, reference), manifest)
            (root / "batch.bin").write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "invalid plan payload"):
                load_plan(root, reference)
            reference.write_text(json.dumps(dict(manifest, batches=[])))
            with self.assertRaisesRegex(ValueError, "differs in batches"):
                load_plan(root, reference)

    def test_id_digest_sorts_and_uses_little_endian_u32(self):
        self.assertEqual(id_digest([256, 1]), hashlib.sha256(bytes([1, 0, 0, 0, 0, 1, 0, 0])).hexdigest())


if __name__ == "__main__":
    unittest.main()
