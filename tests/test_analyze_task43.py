"""Known-answer tests of analyze_task43.py and tools/task43_tables.py on synthetic run directories (no real data)."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

from native.dli.experiments import analyze_task43 as T

REPO = Path(__file__).resolve().parents[1]
KNOBS = [1000, 2000, 4000]
N = 20


def seal(d):
    lines = [hashlib.sha256(f.read_bytes()).hexdigest() + "  ./" + str(f.relative_to(d))
             for f in sorted(d.rglob("*.jsonl"))]
    (d / "SHA256SUMS").write_text("\n".join(lines) + "\n")


def fpg_run(root, name, workload, sets, batches, hits, work, lat, queries=range(N), k=30):
    d = root / name
    (d / "run" / workload).mkdir(parents=True)
    rows = [{"set": s, "batch": b, "query": q, "budget": kn, "recall30_g1": min(hits[i], k), "k_eff": k,
             "scored_total": work[i], "index_scored": work[i] - 10, "rerank_scored": 10,
             "elapsed_ns": lat[i] + q} for s in sets for b in batches for i, kn in enumerate(KNOBS) for q in queries]
    (d / "run" / workload / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    seal(d)
    return {"workload": workload, "dir": str(d)}


def dpg_run(root, name, arm, S, hits, work, lat, queries=range(N)):
    d = root / name
    (d / arm).mkdir(parents=True)
    rows = [{"batch": b, "query": q, "budget": kn, "recall30_g1": hits[i], "k_eff": 30, "scored_total": work[i],
             "client_elapsed_ns": lat[i]} for b in T.BATCHES for i, kn in enumerate(KNOBS) for q in queries]
    (d / arm / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    seal(d)
    return {"arm": arm, "S": S, "dir": str(d)}


ALL_SETS = ["test_ind_" + s for s in ("1", "0.3", "0.1", "0.03", "0.01", "0.003")] + ["test_cor_0.1", "test_cor_0.01"]


class Estimator(unittest.TestCase):
    def test_c1_and_order_statistic(self):
        self.assertEqual(T.w090(np.array([26000, 27000]), np.array([100.0, 200.0]), 1000, 30), (200.0, 1, False))
        self.assertEqual(T.w090(np.array([27000]), np.array([5.0]), 1000, 30), (5.0, 0, True))
        self.assertEqual(T.order_stat(range(10), 0.5), 5.0)
        self.assertEqual(T.order_stat(range(1000), 0.95), 950.0)

    def test_rules(self):
        self.assertEqual(T.decide("A", 0.5, [0.4, 0.6]), "supported")
        self.assertEqual(T.decide("A", 0.95, [0.9, 0.99]), "not supported")
        self.assertEqual(T.decide("B", 1.0, [0.96, 1.04]), "equivalent")
        self.assertEqual(T.bound_rule("worse", [1], []), "not decidable (upper bound)")
        self.assertEqual(T.bound_rule("worse", [], [1]), "worse")


class FPG(unittest.TestCase):
    def test_families_merge_and_k0(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            h = [24, 28, 30]  # crossing between knob 0 and 1 at fraction 0.75
            runs = []
            spec = {"dli_best": ([100, 200, 400], [1000, 2000, 4000]), "e1": ([200, 400, 800], [1000, 2000, 4000]),
                    "hnsw": ([100, 200, 400], [1000, 2000, 4000]), "ivfflat": ([400, 800, 1600], [100, 200, 400]),
                    "cli": ([100, 200, 400], [1, 2, 3]), "ccli": ([50, 100, 200], [1, 2, 3])}
            for arm, (w, l) in spec.items():
                for W in ("W1", "W2"):
                    # two windows (b1-10, b11-20); DLI-best W1 b11-20 further split into two query parts
                    runs.append({**fpg_run(root, f"{arm}-{W}-a", W, ALL_SETS, range(1, 11), h, w, l), "arm": arm})
                    if arm == "dli_best" and W == "W1":
                        for lo, hi in ((0, 10), (10, 20)):
                            runs.append({**fpg_run(root, f"{arm}-{W}-q{lo}", W, ALL_SETS, range(11, 21), h, w, l,
                                                   range(lo, hi)), "arm": arm})
                    else:
                        runs.append({**fpg_run(root, f"{arm}-{W}-b", W, ALL_SETS, range(11, 21), h, w, l),
                                     "arm": arm})
            k0 = fpg_run(root, "k0", "W2", ["test_ind_0.3"], [21], h, [1, 2, 3], [1, 2, 3], k=0)
            out = T.fpg({"runs": runs + [{**k0, "arm": "e1"}]}, root, 30)
            rows = {(r["family"], r["X"], r["Y"], r["workload"], r["set"], r["metric"]): r for r in out["comparisons"]}
            a = rows[("F-PG-A", "dli_best", "e1", "W1", "test_ind_1", "work")]
            self.assertAlmostEqual(a["R"], 0.5)
            self.assertEqual((a["decision"], a["attained"]), ("supported", 20))
            self.assertAlmostEqual(a["index_only"]["R"], 165 / 340)
            self.assertEqual(rows[("F-PG-B", "dli_best", "hnsw", "W2", "test_ind_0.01", "latency")]["decision"],
                             "equivalent")
            self.assertEqual(rows[("F-PG-IVF", "dli_best", "ivfflat", "W1", "test_ind_0.003", "latency")]["decision"],
                             "worse")
            self.assertEqual(rows[("F-PG-CLI", "ccli", "dli_best", "W1", "test_ind_1", "work")]["decision"], "better")
            self.assertEqual(sum(r["family"] == "F-PG-CLI" for r in out["comparisons"]), 22)
            self.assertEqual(sum(r["family"] == "F-PG-B" for r in out["comparisons"]), 22)
            self.assertEqual(rows[("correlated (descriptive)", "dli_best", "e1", "W1", "test_cor_0.1", "work")]
                             ["decision"], "descriptive")
            self.assertEqual(out["per_arm"]["W1/dli_best/test_ind_1"]["5"]["L_ns"], 2000 + N // 2)

            p = root / "FPG.json"
            p.write_text(json.dumps({**out, "seed": T.SEED}))
            md = subprocess.run([sys.executable, "-I", str(REPO / "tools/task43_tables.py"), str(p)],
                                capture_output=True, text=True, check=True).stdout
            self.assertIn("NOT FOR REPORTING", md)
            self.assertIn("| F-PG-A | DLI-best / E1 | W1 ind_1 | work | 0.500 |", md)

    def test_batch_range_excludes_half_written(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            a = fpg_run(root, "a", "W1", ["test_ind_1"], [1, 2, 3], [24, 28, 30], [1, 2, 3], [1, 2, 3])
            b = fpg_run(root, "b", "W1", ["test_ind_1"], [3], [24, 28, 30], [1, 2, 3], [1, 2, 3])
            # window a was cut during batch 3 (admitted 1:3); batch 3 comes from the resumed window b only
            data = T.load_fpg([{**a, "arm": "e1", "batches": "1:3"}, {**b, "arm": "e1", "batches": "3:4"}], root)
            self.assertEqual(sorted(k[1] for k in data[("W1", "e1")]), [1, 2, 3])
            with self.assertRaises(ValueError):  # without the range the half-written batch would duplicate
                T.load_fpg([{**a, "arm": "e1"}, {**b, "arm": "e1"}], root)

    def test_duplicate_rows_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            a = fpg_run(root, "a", "W1", ["test_ind_1"], [1], [24, 28, 30], [1, 2, 3], [1, 2, 3])
            b = fpg_run(root, "b", "W1", ["test_ind_1"], [1], [24, 28, 30], [1, 2, 3], [1, 2, 3])
            with self.assertRaises(ValueError):
                T.load_fpg([{**a, "arm": "e1"}, {**b, "arm": "e1"}], root)


class DPG(unittest.TestCase):
    def test_family_and_not_run(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            h = [24, 28, 30]
            runs = [dpg_run(root, "d1", "dli_best", 1, h, [100, 200, 400], [10, 20, 40]),
                    dpg_run(root, "d2a", "dli_best", 2, h, [200, 400, 800], [10, 20, 40], range(0, 10)),
                    dpg_run(root, "d2b", "dli_best", 2, h, [200, 400, 800], [10, 20, 40], range(10, 20)),
                    dpg_run(root, "h1", "hnsw", 1, h, [10, 20, 40], [1, 2, 4]),
                    dpg_run(root, "h2", "hnsw", 2, h, [10, 20, 40], [1, 2, 4])]
            out = T.dpg({"runs": runs}, root, 30)
            rows = {(r["X"], r["Y"], r["metric"]): r for r in out["comparisons"]}
            self.assertEqual(len(out["comparisons"]), 18)
            r = rows[("dli_best(S=2)", "dli_best(S=1)", "work")]
            self.assertAlmostEqual(r["R"], 2.0)
            self.assertEqual(r["decision"], "worse")
            self.assertEqual(rows[("hnsw(S=2)", "hnsw(S=1)", "latency")]["decision"], "equivalent")
            self.assertEqual(rows[("dli_best(S=4)", "dli_best(S=1)", "work")]["decision"], "not run")
            self.assertEqual(sum(r["decision"] == "not run" for r in out["comparisons"]), 12)


if __name__ == "__main__":
    unittest.main()
