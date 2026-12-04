import unittest
from native.dli.experiments.task43_plan_gate import require_plan

class PlanGateTests(unittest.TestCase):
    def plan(self, node):
        return [{"Plan": {"Node Type": "Limit", "Actual Rows": 30, "Plans": [node]}}]

    def test_named_ann(self):
        plan = self.plan({"Node Type": "Index Scan", "Index Name": "dli_idx", "Actual Rows": 30})
        self.assertEqual(require_plan(plan, index_name="dli_idx")["mode"], "ann")
        with self.assertRaises(ValueError):
            require_plan(plan, index_name="hnsw_idx")

    def test_exact_and_reject_index(self):
        exact = self.plan({"Node Type": "Seq Scan", "Relation Name": "live", "Actual Rows": 100})
        self.assertEqual(require_plan(exact, relation="live")["mode"], "exact")
        ann = self.plan({"Node Type": "Index Scan", "Index Name": "dli_idx", "Actual Rows": 30})
        with self.assertRaises(ValueError):
            require_plan(ann, relation="live")

    def test_requires_analyze(self):
        with self.assertRaises(ValueError):
            require_plan([{"Plan": {"Node Type": "Seq Scan", "Relation Name": "live"}}], relation="live")

if __name__ == "__main__":
    unittest.main()
