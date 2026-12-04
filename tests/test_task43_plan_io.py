import hashlib
import json
import struct
import tempfile
import unittest
from pathlib import Path
from native.dli.experiments.task43_plan_io import CheckedPlan

def digest(data):
    return hashlib.sha256(data).hexdigest()

class PlanTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        files = {"payload.u16": struct.pack("<HH", 12, 14),
                 "gold.u64": struct.pack("<30Q", 1, 2, *([0] * 28)),
                 "tie.u64": struct.pack("<Q", 2),
                 "offset.u64": struct.pack("<QQ", 0, 1)}
        for path, data in files.items():
            (self.root / path).write_bytes(data)
        meta = {"n": 1, "k_eff": 2, "stored_gold": "gold.u64",
                "tie": "tie.u64", "tie_offsets": "offset.u64"}
        p = {"rows": 2, "files": {k: digest(v) for k, v in files.items()},
             "payload_fields": [{"key": "r", "file": "payload.u16", "sha256": digest(files["payload.u16"])}],
             "batches": [{"sets": {"test": meta}}]}
        raw = json.dumps(p).encode()
        (self.root / "plan.json").write_bytes(raw)
        self.plan = CheckedPlan(self.root / "plan.json", digest(raw))
        self.addCleanup(self.tmp.cleanup)

    def test_payload_and_gold(self):
        self.assertEqual(self.plan.payload("r"), [12, 14])
        self.assertEqual(self.plan.gold(0, "test")["ties"], [[2]])
        self.assertEqual(self.plan.gold(0, "test")["gold"][0][:2], [1, 2])

    def test_wrong_hash_and_tamper(self):
        with self.assertRaises(ValueError):
            CheckedPlan(self.root / "plan.json", "bad")
        (self.root / "gold.u64").write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            self.plan.gold(0, "test")

    def test_unknown_payload(self):
        with self.assertRaises(ValueError):
            self.plan.payload("unknown")

if __name__ == "__main__":
    unittest.main()
