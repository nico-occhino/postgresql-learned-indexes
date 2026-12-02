"""Schema-only known answers, independent of production results."""
import unittest
from normalize_agreement import independent, peer
from compare import compare


class Normalization(unittest.TestCase):
    def records(self,variant="primary",label="primary"):
        metric=dict(R=.8,ci95=[.7,.9],ci_bonferroni=[.6,1.],decision="better",resamples_not_reached=2)
        original=dict(comparisons=[dict(dataset="fixture",workload="W1",family="A9-B",
             gold_variant=variant,comparison=["DLI-best","S-LMI/4"],label=label,
             analysis_label="primary" if variant=="primary" else "sensitivity (A9.6c)",
             attained_share=1.,upper_bound_batches=[[],[1]],metrics={"work":metric,"latency":metric})])
        labels=[] if label in ("primary","sensitivity (A9.6c)") else [label]
        if variant=="f16_query":
            labels.append("sensitivity (A9.6c)")
        other=dict(comparisons=[dict(dataset="fixture",workload="W1",family="A9-B",
            variant="primary" if variant=="primary" else "f16q",X="DLI-best",Y="S-LMI4",
            metric=name,attained_share=1.,upper_bound_batches={"X":[],"Y":[1]},labels=labels,**metric)
            for name in ("work","latency")])
        return original,other

    def test_primary(self):
        a,b=self.records()
        self.assertTrue(compare(independent(a),peer(b))["pass"])

    def test_sensitivity(self):
        a,b=self.records("f16_query","sensitivity (A9.6c)")
        self.assertTrue(compare(independent(a),peer(b))["pass"])

    def test_a75_without_verdict(self):
        a,b=self.records(label="incomplete, descriptive (A7.5)")
        for c in a["comparisons"]:
            for v in c["metrics"].values():
                v.pop("decision",None)
        for c in b["comparisons"]:
            c.pop("decision",None)
        self.assertTrue(compare(independent(a),peer(b))["pass"])


if __name__=="__main__":
    unittest.main()
