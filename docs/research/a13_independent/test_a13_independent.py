"""Known-answer tests of the independent A13 analyzer on synthetic run directories (no real data)."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

import a13_independent as A

KNOBS = [1000, 2000, 4000]
N = 40


def write_run(archive, arm, batches, hits, work, lat=None, policy=None, extra=None, dirname="run"):
    """hits/work: per knob, one value for every query; lat: per knob latency ns for every query."""
    policy = policy or A.POLICY[arm]
    run = archive / dirname
    for b in batches:
        d = run / f"batch_{b:02d}"
        d.mkdir(parents=True)
        rows, timed = [], []
        for i, kn in enumerate(KNOBS):
            for q in range(N):
                rows.append({"set": "test", "query": q, "policy": policy, "budget": kn, "recall30_g1": hits[i],
                             "scored_total": work[i]})
                timed.append({"set": "test", "query": q, "policy": policy, "budget": kn, "recall30_g1": hits[i],
                              "elapsed_ns": (lat[i] if lat else 1000) + q})
        if arm == "HNSW":
            rows += [{"set": "test", "query": q, "policy": "hnsw_exact", "budget": 0, "recall30_g1": 30,
                      "scored_total": 0} for q in range(N)]
        rows += extra or []
        (d / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        (d / "timed_rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in timed))
    lines = []
    for f in sorted(archive.rglob("*.jsonl")):
        lines.append(hashlib.sha256(f.read_bytes()).hexdigest() + "  ./" + str(f.relative_to(archive)))
    (archive / "SHA256SUMS").write_text("\n".join(lines) + "\n")
    return str(run)


class Estimator(unittest.TestCase):
    def test_c1_boundary_interpolation_upper(self):
        self.assertEqual(A.w090(np.array([26000, 27000]), np.array([100.0, 200.0]), 1000, 30), (200.0, 1, False))
        W, i, up = A.w090(np.array([24000, 28000]), np.array([100.0, 200.0]), 1000, 30)
        self.assertAlmostEqual(W, 175.0)
        self.assertEqual(A.w090(np.array([27000]), np.array([50.0]), 1000, 30), (50.0, 0, True))
        self.assertEqual(A.w090(np.array([100]), np.array([50.0]), 1000, 30), (None, None, False))

    def test_percentile_order_statistic(self):
        self.assertEqual(A.percentile(range(1000), 0.5), 500.0)  # s[500], not the mean of s[499] and s[500]
        self.assertEqual(A.percentile([3, 1, 2, 4], 0.5), 3.0)

    def test_bound_rule(self):
        self.assertEqual(A.bound_rule("better", [5], []), "better")
        self.assertEqual(A.bound_rule("worse", [5], []), "not decidable (upper bound)")
        self.assertEqual(A.bound_rule("worse", [], [5]), "worse")
        self.assertEqual(A.bound_rule("not supported", [], [5]), "not supported")
        self.assertEqual(A.bound_rule("supported", [5], [5]), "not decidable (upper bound)")


class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def arm(self, name, hits, work, lat=None, batches=A.EVALUATED, **kw):
        return {"arm": name, "dirs": [write_run(self.root / name.replace("/", "_"), name, batches, hits, work, lat,
                                                **kw)]}

    def test_families_with_planted_values(self):
        # Every arm crosses 0.90 between knob 0 (hits 24/30) and knob 1 (hits 28/30): fraction 0.75.
        h = [24, 28, 30]
        runs = [self.arm("DLI-best", h, [100, 200, 400], [10_000, 20_000, 40_000]),
                self.arm("E1", h, [200, 400, 800]),
                self.arm("HNSW", h, [100, 200, 400], [10_000, 20_000, 40_000]),
                self.arm("IVF/5", h, [400, 800, 1600], [1_000, 2_000, 4_000]),
                self.arm("CLI", h, [100, 200, 400]),
                self.arm("C-CLI", h, [50, 100, 200])]
        out = A.analyze({"runs": runs}, self.root, 50)
        per = out["per_arm"]["DLI-best"]["5"]
        self.assertAlmostEqual(per["W"], 175.0)
        self.assertEqual(per["grid_point"], 2000)
        self.assertEqual(per["L_ns"], 20_000 + N // 2)
        rows = {(r["X"], r["Y"], r["metric"]): r for r in out["comparisons"]}
        a = rows[("DLI-best", "E1", "work")]
        self.assertAlmostEqual(a["R"], 0.5)
        self.assertEqual(a["decision"], "supported")
        self.assertEqual(a["batches"], [5, 10, 15, 20])
        self.assertEqual(rows[("DLI-best", "HNSW", "work")]["decision"], "equivalent")
        self.assertEqual(rows[("DLI-best", "HNSW", "latency")]["decision"], "equivalent")
        self.assertEqual(rows[("DLI-best", "IVF/5", "work")]["decision"], "better")
        self.assertEqual(rows[("DLI-best", "IVF/5", "latency")]["decision"], "worse")
        self.assertEqual(rows[("CLI", "E1", "work")]["decision"], "better")
        self.assertEqual(rows[("C-CLI", "CLI", "work")]["decision"], "exploratory (no decision)")
        self.assertAlmostEqual(rows[("C-CLI", "CLI", "work")]["R"], 0.5)
        self.assertTrue(all(g["pass"] for g in out["gates"].values()), out["gates"])

    def test_upper_bound_attainment_and_missing_arm(self):
        runs = [self.arm("DLI-best", [28, 29, 30], [100, 200, 400]),  # first-point crossing: upper bound on X
                self.arm("E1", [24, 28, 30], [200, 400, 800])]
        out = A.analyze({"runs": runs}, self.root, 20)
        rows = {(r["X"], r["Y"], r["metric"]): r for r in out["comparisons"]}
        a = rows[("DLI-best", "E1", "work")]
        self.assertEqual(a["upper_bound_x"], [5, 10, 15, 20])
        self.assertEqual(a["decision"], "supported")  # survives an upper bound on DLI-best
        self.assertEqual(rows[("DLI-best", "HNSW", "work")]["decision"], "not run")

    def test_windows_join_and_duplicates_rejected(self):
        h, w = [24, 28, 30], [100, 200, 400]
        first = write_run(self.root / "w1", "E1", [0, 5, 10], h, w)
        second = write_run(self.root / "w2", "E1", [15, 20], h, w)
        data, source, _ = A.load_arm({"arm": "E1", "dirs": [first, second]}, self.root)
        self.assertEqual(sorted(data), [0, 5, 10, 15, 20])
        dup = write_run(self.root / "w3", "E1", [20], h, w)
        with self.assertRaises(ValueError):
            A.load_arm({"arm": "E1", "dirs": [first, second, dup]}, self.root)

    def test_checksum_mismatch(self):
        run = write_run(self.root / "x", "E1", [5], [24, 28, 30], [1, 2, 3])
        f = Path(run) / "batch_05" / "rows.jsonl"
        f.write_text(f.read_text().replace('"query": 0,', '"query": 0 ,', 1))
        with self.assertRaises(ValueError):
            A.load_arm({"arm": "E1", "dirs": [run]}, self.root)

    def test_gates(self):
        bad_known = self.arm("E1", [24, 28, 29], [100, 200, 400])  # exhaustive point below 0.999
        drop = self.arm("DLI-best", [24, 28, 30], [100, 300, 200])  # non-monotone work
        ctrl = [{"set": "test", "query": q, "policy": "proportional", "budget": kn, "recall30_g1": 30,
                 "scored_total": 7} for kn in KNOBS for q in range(N)]
        native = {"arm": "DLI-best", "dirs": [write_run(self.root / "nat", "DLI-best", [5], [24, 28, 30],
                                                        [100, 200, 400], extra=ctrl)]}
        widen = self.arm("IVF/5", [24, 28, 30], [100, 300, 290])  # 2000 -> 4000 = min(2n, B), drop 10 < 30
        for entry, gate in ((bad_known, "known_answer"), (drop, "monotone"), (native, "native_control")):
            data, _, policy = A.load_arm(entry, self.root)
            _, g = A.observe(entry["arm"], data, policy)
            self.assertFalse(g["pass"], gate)
            self.assertGreater(g["counts"][gate], 0, gate)
        data, _, policy = A.load_arm(widen, self.root)
        _, g = A.observe("IVF/5", data, policy)
        self.assertTrue(g["pass"], g)
        self.assertEqual(g["counts"]["widening_restarts"], 5)


if __name__ == "__main__":
    unittest.main()
