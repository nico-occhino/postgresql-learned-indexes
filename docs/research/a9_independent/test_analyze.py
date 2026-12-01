"""Synthetic known answers only. No cluster files are opened."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from analyze import crossing, estimate, analyze, bound_adjust


def arm(scale=1., recalls=(.6, 1.), timing=1.):
    return {1: (np.tile(np.array(recalls)[:, None], (1, 4)),
                np.tile(np.array([10., 30.])[:, None], (1, 4)) * scale,
                np.full((2, 4), timing))}


class KnownAnswers(unittest.TestCase):
    def test_interpolation(self):
        value, state, bracket, fraction = crossing(np.array([.6, 1.]), np.array([10., 30.]))
        self.assertAlmostEqual(value, 25.)
        self.assertEqual((state, bracket), ("interpolated", [0, 1]))
        self.assertAlmostEqual(fraction, .75)

    def test_never_attained(self):
        r = estimate(arm(recalls=(.2, .8)), arm(), [1], "A9-A", 14)
        self.assertEqual(r["attained_share"], 0)
        self.assertIsNone(r["metrics"]["work"]["R"])
        self.assertEqual(r["metrics"]["work"]["decision"], "not attained")

    def test_identical_arms(self):
        r = estimate(arm(), arm(), [1], "A9-B", 56)
        for metric in ("work", "latency"):
            self.assertEqual(r["metrics"][metric]["R"], 1.)
            self.assertEqual(r["metrics"][metric]["ci95"], [1., 1.])
            self.assertEqual(r["metrics"][metric]["ci_bonferroni"], [1., 1.])
            self.assertEqual(r["metrics"][metric]["decision"], "equivalent")
            self.assertEqual(r["metrics"][metric]["valid_resamples"], 10_000)

    def test_equivalence_margin(self):
        r = estimate(arm(1.02), arm(), [1], "A9-B", 56)
        self.assertAlmostEqual(r["metrics"]["work"]["R"], 1.02)
        self.assertEqual(r["metrics"]["work"]["decision"], "equivalent")

    def test_upper_bound_direction(self):
        r = estimate(arm(.8, (.95, 1.)), arm(.6), [1], "A9-B", 56)
        self.assertEqual(r["upper_bound_batches"], [[1], []])
        self.assertEqual(r["metrics"]["work"]["decision"], "better")
        self.assertEqual(bound_adjust("equivalent", False, True, "A9-B"), "not decidable (upper bound)")
        self.assertEqual(bound_adjust("supported", False, True, "A9-A"), "not decidable (upper bound)")
        self.assertEqual(bound_adjust("worse", False, True, "A9-B"), "worse")
        self.assertEqual(bound_adjust("better", True, True, "A9-B"), "not decidable (upper bound)")

    def test_family_a_supported(self):
        r = estimate(arm(.8), arm(), [1], "A9-A", 14)
        self.assertEqual(r["metrics"]["work"]["decision"], "supported")

    def test_paired_stochastic_queries(self):
        recall=np.array([[.4,.6,.7,.5],[1.,.95,.98,1.]])
        work=np.array([[8.,9.,10.,11.],[30.,40.,35.,31.]])
        a={1:(recall,work,None)}
        r=estimate(a,a,[1],"A9-C",70,resamples=250)
        self.assertEqual(r["metrics"]["work"]["R"],1.)
        self.assertEqual(r["metrics"]["work"]["ci95"],[1.,1.])

    def test_low_attainment(self):
        a,b=arm(),arm()
        a[2]=arm(recalls=(.1,.8))[1]
        b[2]=arm()[1]
        r=estimate(a,b,[1,2],"A9-B",56,resamples=100)
        self.assertEqual(r["attained_share"],.5)
        self.assertEqual(r["metrics"]["work"]["decision"],"descriptive (attainment below 80%)")

    def test_manifest_ingestion_and_failed_gate(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)
            lines = []
            for b in range(21):
                for budget, hits, work in ((1, 18, 10), (2, 30, 30)):
                    for q in range(2):
                        lines.append(dict(batch=b, set="test", query=q, budget=budget,
                            recall30_g1=hits, scored_total=work))
            raw = b"".join((json.dumps(x)+"\n").encode() for x in lines)
            (path/"synthetic.jsonl").write_bytes(raw)
            a = dict(name="DLI-best", gate="pass", plan_sha256="fixture", batches=list(range(21)),
                grid=[1, 2], query_ids=[0, 1], files=[dict(path="synthetic.jsonl",
                sha256=hashlib.sha256(raw).hexdigest(), kind="work")])
            b = dict(a, name="E1", gate="failed")
            manifest = dict(family_sizes={"A9-A":14,"A9-B":56,"A9-C":70},
                comparisons=[dict(dataset="fixture",workload="W1",family="A9-A",
                    gold_variant="primary",plan_sha256="fixture",left=a,right=b)])
            r = analyze(manifest,path)
            self.assertEqual(r["comparisons"][0]["label"],"failed gate")
            self.assertEqual(r["family_A9_A"]["primary"]["supported"],0)


if __name__ == "__main__":
    unittest.main()
