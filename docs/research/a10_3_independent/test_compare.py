import unittest

from compare import compare


class ComparisonFixture(unittest.TestCase):
    def row(self, x="A", y="B", metric="work", r=1.0, decision="equivalent"):
        return {"X": x, "Y": y, "metric": metric, "decision": decision,
                "status": "ok", "batches": [1], "attained_both": 1,
                "attained_share": 1.0, "resamples_not_reached": 0,
                "upper_bound_batches": {"A": [], "B": []},
                "R": r, "ci95": [r, r], "ci_bonferroni": [r, r],
                "per_batch": {"1": {"X": 10.0, "Y": 10.0,
                                    "X_kind": "interpolated", "Y_kind": "interpolated"}}}

    def test_exact_agreement(self):
        rows = [self.row(x=str(i), decision="not run" if i >= 12 else "equivalent")
                for i in range(18)]
        self.assertEqual(compare({"comparisons": rows}, {"comparisons": rows})["verdict"], "AGREE")

    def test_endpoint_and_batch_mismatch(self):
        rows = [self.row(x=str(i)) for i in range(18)]
        peer = [self.row(x=str(i)) for i in range(18)]
        peer[3]["ci95"][1] += 0.001
        peer[4]["per_batch"]["1"]["X"] += 0.001
        result = compare({"comparisons": rows}, {"comparisons": peer})
        self.assertEqual(result["verdict"], "DISAGREE")
        self.assertEqual(len(result["mismatches"]), 2)


if __name__ == "__main__":
    unittest.main()
