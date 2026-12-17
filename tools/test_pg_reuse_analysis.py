"""Planted answers for the page-reuse analysis. No real data."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import numpy as np

import pg_reuse_analysis as A


class Latency(unittest.TestCase):
    def jobs(self, factors):
        rng = np.random.default_rng(1)
        base = rng.lognormal(16, 0.5, (4, 5, A.N))
        return {o: {"off": base, "on": base * f} for o, f in zip(A.ORDERS, factors)}

    def test_planted_ratio_and_rule(self):
        with mock.patch.object(A, "RESAMPLES", 200):
            r = A.ratio(self.jobs((1.02, 1.02)))
            self.assertAlmostEqual(r["ratio"], 1.02)
            self.assertAlmostEqual(r["ci95"][0], 1.02)
            self.assertEqual(r["decision"], "within tolerance")
            r = A.ratio(self.jobs((1.21, 1.0)))
            self.assertAlmostEqual(r["ratio"], 1.1)  # geometric mean over the two orders
            self.assertAlmostEqual(r["per_order"]["off-on"], 1.21)
            self.assertEqual(r["decision"], "author decides")

    def test_interval_must_lie_inside(self):
        jobs = self.jobs((1.0, 1.0))
        rng = np.random.default_rng(2)
        for o in A.ORDERS:
            jobs[o]["on"] = jobs[o]["on"] * rng.lognormal(0, 1.5, jobs[o]["on"].shape)
        with mock.patch.object(A, "RESAMPLES", 200):
            r = A.ratio(jobs)
        self.assertLess(r["ci95"][0], r["ci95"][1])
        self.assertEqual(r["decision"], "author decides")

    def test_middle(self):
        self.assertEqual(A.middle(np.array([4.0, 1, 3, 2])), 3.0)


class Archives(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def seal(self, folder):
        text = "".join(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  ./{f.relative_to(folder)}\n"
                       for f in sorted(folder.rglob("*")) if f.is_file())
        (folder / "SHA256SUMS").write_text(text)
        return hashlib.sha256(text.encode()).hexdigest()

    def job(self, change=0, option="true"):
        d = self.root / "job"
        for setting in A.SETTINGS:
            s = d / setting
            s.mkdir(parents=True)
            on = setting == "on"
            (s / "gates.json").write_text('{"pass": true}')
            rows = [dict(arm="e1", batch=b, budget=k, query=q, ids=[q], recall30_g1=27, scored_total=k + (change if on else 0),
                         shard_server_ns=[1000 + q]) for b in A.BATCHES for k in A.BUDGETS + (A.FULL,) for q in range(A.N)]
            (s / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
            census = dict(main_pages=10 - on, reusable_pages=1, unclassified_unreachable_pages=0 if on else 4)
            options = [f"recycle_drained_buffer={option}"] if on else ["temporal=true"]
            (s / "census.json").write_text(json.dumps(dict(options=options, census=census, index_bytes=80 if on else 100)))
            shard = dict(publications=[dict(model_sha256="m" + ("x" if on and change else ""))], vacuum=[])
            (s / "batches.jsonl").write_text(json.dumps(dict(shards=[shard])) + "\n")
        (d / "driver_complete.json").write_text('{"complete": true}')
        (d / "cpu.txt").write_text("Model name: X")
        return self.seal(d)

    def test_cell(self):
        entries = []
        pin = self.job(change=7)
        for o in A.ORDERS:
            entries.append(dict(workload="W1", arm="e1", order=o, dir="job", sha256sums_sha256=pin, host="h"))
        with mock.patch.object(A, "CELLS", [("W1", "e1")]), mock.patch.object(A, "RESAMPLES", 20):
            cell, = A.paired(self.root, dict(b1=entries))
        o = cell["orders"]["off-on"]
        self.assertEqual((o["rows"], o["rows_identical"], o["models_different"], o["size_ratio"]), (6000, 0, 1, 0.8))
        self.assertEqual((o["off"]["unreachable"], o["on"]["unreachable"]), (4, 0))
        self.assertEqual(o["on"]["work"]["20/5000"], 5007)
        self.assertAlmostEqual(o["on"]["recall"]["5/80000"], 0.9)
        self.assertEqual(cell["latency"]["ratio"], 1.0)

    def test_wrong_setting_and_altered_file(self):
        pin = self.job(option="false")
        with self.assertRaises(ValueError):
            A.window(A.archive(self.root / "job", pin), "e1")
        (self.root / "job/on/rows.jsonl").write_text("")
        with self.assertRaises(ValueError):
            A.archive(self.root / "job", pin)("on/rows.jsonl")


if __name__ == "__main__":
    unittest.main()
