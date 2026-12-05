"""Synthetic known answers only. No cluster files are opened."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from analyze import crossing, estimate, analyze, bound_adjust, read_arm


def arm(scale=1., recalls=(.6, 1.), timing=1.):
    hits=np.rint(np.array(recalls)*30).astype(np.int64)
    return {1: (np.tile(hits[:, None], (1, 4)),
                np.tile(np.array([10., 30.])[:, None], (1, 4)) * scale,
                np.full((2, 4), timing))}


class KnownAnswers(unittest.TestCase):
    def test_primary_shared_rng_advances_after_prior_comparison(self):
        rng = np.random.default_rng(20261204)
        left = arm(recalls=(.6, 1.))
        right = arm(scale=1.03, recalls=(.6, 1.))
        initial = rng.bit_generator.state
        estimate(left, right, [1], 'A9-B', 30, resamples=13, rng=rng)
        self.assertNotEqual(rng.bit_generator.state, initial)
        continued = estimate(left, right, [1], 'A9-B', 30, resamples=13, rng=rng)
        reset = estimate(left, right, [1], 'A9-B', 30, resamples=13)
        self.assertEqual(continued['metrics']['work']['R'], reset['metrics']['work']['R'])
        # The independent A9 call uses its own seed and leaves the caller's
        # stream untouched; the primary comparison continues consuming it.
        after = rng.bit_generator.state
        estimate(left, right, [1], 'A9-B', 30, resamples=13)
        self.assertEqual(rng.bit_generator.state, after)

    def test_interpolation(self):
        value, state, bracket, fraction = crossing(np.array([18, 30]), np.array([10., 30.]), 1)
        self.assertAlmostEqual(value, 25.)
        self.assertEqual((state, bracket), ("interpolated", [0, 1]))
        self.assertAlmostEqual(fraction, .75)


    def test_static_widening_drop_is_accepted(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            rows=[]
            for budget,hits,values in ((1,18,[40,10]),(2,30,[20,80])):
                for query,work in enumerate(values):
                    rows.append(dict(batch=1,set="test",budget=budget,query=query,
                                     recall30_g1=hits,scored_total=work))
            data="".join(json.dumps(row)+"\n" for row in rows).encode()
            (root/"rows.jsonl").write_bytes(data)
            spec=dict(gate="pass",batches=[1],grid=[1,2],query_ids=[0,1],
                      files=[dict(path="rows.jsonl",sha256=hashlib.sha256(data).hexdigest(),kind="work")])
            loaded=read_arm(spec,root)
            self.assertLess(loaded[1][1][1,0],loaded[1][1][0,0])
            self.assertAlmostEqual(crossing(loaded[1][0].astype(int).sum(axis=1),loaded[1][1].mean(axis=1),2)[0],43.75)

    def test_c1_exact_boundary(self):
        # 27,000 hits of 30,000 reach 0.90 even if a float axis mean falls below it.
        hits=np.array([27000, 28000],dtype=np.int64)
        value,state,bracket,_=crossing(hits,np.array([100.,200.]),1000)
        self.assertEqual((value,state,bracket),(100.,"upper_bound",[0]))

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
        recall=np.array([[12,18,21,15],[30,28,29,30]])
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



    def test_bonferroni_levels(self):
        for family,size in (("A9-A",14),("A9-B",56),("A9-C",70)):
            a={1:(arm()[1][0],arm()[1][1],None)}
            with patch("analyze.np.quantile",side_effect=[np.array([1.,1.]),np.array([1.,1.])]) as quantile:
                estimate(a,a,[1],family,size,resamples=2)
            np.testing.assert_allclose(quantile.call_args_list[1].args[1],
                                       [.05/size/2,1-.05/size/2],rtol=0,atol=0)

    def test_comparison_protocol(self):
        import copy
        from compare import compare
        c=dict(dataset="fixture",workload="W1",family="A9-A",gold_variant="primary",
               comparison=["DLI-best","E1"],label="primary",analysis_label="primary",
               attained_share=1.,upper_bound_batches=[[],[]],
               metrics={"work":dict(R=.8,ci95=[.79,.81],ci_bonferroni=[.78,.82],
                  decision="supported",valid_resamples=10_000,resamples_not_reached=0)})
        a=dict(manifest_sha256="same",comparisons=[c],family_A9_A={})
        self.assertTrue(compare(a,copy.deepcopy(a))["pass"])
        b=copy.deepcopy(a)
        b["comparisons"][0]["metrics"]["work"]["R"]+=1e-8
        self.assertFalse(compare(a,b)["pass"])
        b=copy.deepcopy(a)
        b["comparisons"][0]["metrics"]["work"]["decision"]="not supported"
        self.assertFalse(compare(a,b)["pass"])

    def test_frozen_family_sizes(self):
        for family,size in (("A9-A",14),("A9-B",56),("A9-C",70)):
            manifest={"family_sizes":{"A9-A":14,"A9-B":56,"A9-C":70},"comparisons":[]}
            self.assertEqual(analyze(manifest,Path("."))["family_sizes"][family],size)
            manifest["family_sizes"][family]=size-1
            with self.assertRaises(ValueError):
                analyze(manifest,Path("."))

    def test_ordinary_interval_decides(self):
        # Planted ordinary CI supports A; the wider adjusted CI crosses parity.
        with patch("analyze.np.quantile", side_effect=[np.array([.78,.82]),np.array([.65,1.1])]):
            a={1:(arm(.8)[1][0],arm(.8)[1][1],None)}
            b={1:(arm()[1][0],arm()[1][1],None)}
            result=estimate(a,b,[1],"A9-A",14,resamples=20)["metrics"]["work"]
        self.assertEqual(result["ci95"],[.78,.82])
        self.assertEqual(result["ci_bonferroni"],[.65,1.1])
        self.assertEqual(result["decision"],"supported")

    def test_whole_resample_rejection(self):
        recall=np.array([[12,12,12,12],[24,24,30,30]])
        work=arm()[1][1]
        timed=np.ones((2,4))
        a={1:(recall,work,timed)}
        b=arm()
        total=10_000
        rng=np.random.default_rng(20261204)
        rejected=sum(10*sum(recall[1,rng.integers(4,size=4)])<9*30*4 for _ in range(total))
        result=estimate(a,b,[1],"A9-B",56)
        self.assertEqual(result["metrics"]["work"]["resamples_not_reached"],rejected)
        self.assertEqual(result["metrics"]["work"]["valid_resamples"],total-rejected)
        self.assertEqual(result["metrics"]["latency"]["resamples_not_reached"],0)
        self.assertEqual(result["metrics"]["latency"]["valid_resamples"],total)

    def test_shared_fixture(self):
        from build_fixture import build
        expected=json.loads((Path(__file__).parent/"fixture_expected.json").read_text())
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)/"fixture"
            build(root)
            manifest=json.loads((root/"manifest.json").read_text())
            def fast(*args,**kwargs):
                return estimate(*args,**kwargs,resamples=20)
            with patch("analyze.estimate",side_effect=fast):
                result=analyze(manifest,root)
            for cell in result["comparisons"]:
                known=expected[cell["case_id"]]
                if cell["case_id"] == "a75":
                    self.assertEqual(cell["joint_batches"],list(range(1,20)))
                    self.assertFalse(cell["full_completeness_gate"])
                    for metric in cell["metrics"].values():
                        self.assertNotIn("decision",metric)
                self.assertEqual(cell["label"],known["label"])
                self.assertEqual(cell["attained_share"],known["attained_share"])
                work=cell["metrics"].get("work",{})
                self.assertEqual(work.get("decision"),known["work_decision"])
                if known["R"] is None:
                    self.assertIsNone(work.get("R"))
                else:
                    self.assertAlmostEqual(work["R"],known["R"],places=12)
            self.assertEqual(result["family_A9_A"]["primary"]["supported"],2)
            self.assertEqual(result["family_A9_A"]["f16_query"]["supported"],1)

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
