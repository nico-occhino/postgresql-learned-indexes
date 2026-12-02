"""Receipt-only integrity checker known answers on temporary synthetic archives."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from check_archives import inspect, PRIMARY_COMMIT
from draft_inputs import build


class ArchiveChecks(unittest.TestCase):
    def fixture(self,root):
        item=dict(job="999.pbs-m1.metacentrum.cz",dataset="synthetic",workload="W1",
                  arm="E1",kind="native",plan_variant="primary",expected_commit=PRIMARY_COMMIT,
                  status="completed, gates pass")
        archive=root/"a9-20261130/results/synthetic-999.pbs-m1.metacentrum.cz"
        archive.mkdir(parents=True)
        for name,value in (("gates.json",{"pass":True}),("oracle.json",{"pass":True}),
                           ("COMPLETE.json",{"job":item["job"],"commit":PRIMARY_COMMIT})):
            (archive/name).write_text(json.dumps(value))
        plan=root/"a9-20261130/plans/synthetic-W1/plan.json"
        plan.parent.mkdir(parents=True)
        plan.write_text("{}")
        (archive/"plan.json.sha256").write_text(hashlib.sha256(plan.read_bytes()).hexdigest()+" plan.json\n")
        (archive/"SHA256SUMS").write_text("".join(hashlib.sha256((archive/name).read_bytes()).hexdigest()+"  "+name+"\n"
            for name in ("gates.json","oracle.json","plan.json.sha256")))
        return item,archive

    def test_receipt_and_digest(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            item,archive=self.fixture(root)
            result=inspect(root,item)
            self.assertEqual(result["disagreements"],[])
            self.assertTrue(result["checksum_pass"])
            drafted=build(root,{"jobs":[result],"source_manifests":[]})
            self.assertEqual(drafted["issues"],[])
            self.assertEqual(drafted["inputs"][0]["plan_sha256"],drafted["inputs"][0]["archived_plan_sha256"])

    def test_corruption(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            item,archive=self.fixture(root)
            (archive/"gates.json").write_text('{"pass":false}')
            result=inspect(root,item)
            self.assertFalse(result["checksum_pass"])
            self.assertFalse(result["gate_pass"])
            self.assertEqual(len(result["disagreements"]),2)


    def test_a75_gate_plan_receipt_binding(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            item,archive=self.fixture(root)
            item["job"]="26183789.pbs-m1.metacentrum.cz"
            changed=archive.parent/("synthetic-"+item["job"])
            archive.rename(changed)
            receipt=inspect(root,item)
            gate=changed.parent/"gate-26209089.pbs-m1.metacentrum.cz"
            gate.mkdir()
            (gate/"killed-run.sha256").write_text("# synthetic checksum manifest")
            for filename in ("oracle.json","gates_batches_0_19.json"):
                (gate/filename).write_text('{"pass":true}')
            (gate/"plan.json.sha256").write_text(receipt["plan_sha256"]+" plan.json")
            check={"jobs":[receipt],"source_manifests":[]}
            drafted=build(root,check)
            self.assertEqual(drafted["issues"],[])
            self.assertEqual(drafted["inputs"][0]["analysis_batches"],list(range(1,20)))
            (gate/"plan.json.sha256").write_text("foreign plan.json")
            self.assertEqual(build(root,check)["issues"][0]["problem"],"A7.5 plan receipt disagrees")

    def test_commit_mismatch(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            item,archive=self.fixture(root)
            receipt=json.loads((archive/"COMPLETE.json").read_bytes())
            receipt["commit"]="foreign"
            (archive/"COMPLETE.json").write_text(json.dumps(receipt))
            self.assertIn("completion commit/job differs from manifest",inspect(root,item)["disagreements"])


if __name__=="__main__":
    unittest.main()
