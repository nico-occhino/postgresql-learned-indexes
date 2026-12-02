"""Normalize output fields only. Does not calculate an estimate or interval."""
import argparse
import json
from pathlib import Path

HNSW_CAUTION = "work only against HNSW: never reported on its own (section 5.2)"


def decision_wording(value):
    return "descriptive" if value == "descriptive (attainment below 80%)" else value


INPUT_SHA = "78acc0832519d8cc5672d90495d71ae5a8f2dcfdc9c5c9cabbb523b64984ba8c"


def arm_name(value):
    return "S-LMI4" if value == "S-LMI/4" else value


def bound_lists(value, x, y):
    if isinstance(value,list):
        return value
    if isinstance(value,dict):
        for a,b in (("X","Y"),("A","B"),(x,y)):
            if a in value and b in value:
                return [value[a],value[b]]
    raise ValueError(f"unrecognised bound-batch schema: {value!r}")


def independent(raw):
    rows=[]
    for c in raw["comparisons"]:
        selected=("work","latency") if c["family"]=="A9-B" else ("work",)
        x,y=map(arm_name,c["comparison"])
        for metric in selected:
            v=c["metrics"].get(metric,{})
            labels=[]
            if c["label"] not in ("primary","sensitivity (A9.6c)"):
                labels.append(c["label"])
            if c.get("exploratory"):
                labels.append("exploratory (C-CLI)")
            if c["gold_variant"]=="f16_query":
                labels.append("sensitivity (A9.6c)")
            if c["family"] == "A9-C" and y == "HNSW":
                labels.append(HNSW_CAUTION)
            row=dict(dataset=c["dataset"],workload=c["workload"],family=c["family"],
                     gold_variant=c["gold_variant"],comparison=[x,y,metric],
                     label=sorted(labels),analysis_label=c.get("analysis_label",
                     "primary" if c["gold_variant"]=="primary" else "sensitivity (A9.6c)"),
                     execution_error=c.get("error"),
                     attained_share=c.get("attained_share"),upper_bound_batches=c.get("upper_bound_batches"),
                     metrics={metric:{k:v.get(k) for k in ("R","ci95","ci_bonferroni","decision","resamples_not_reached")}})
            row["metrics"][metric]["decision_before_bound_rule"] = (
                v.get("unadjusted_decision") if v.get("decision") == "not decidable (upper bound)" else None)
            row["metrics"][metric]["decision"] = decision_wording(row["metrics"][metric]["decision"])
            rows.append(row)
    return dict(manifest_sha256=INPUT_SHA,comparisons=rows)


def peer(raw):
    rows=[]
    for c in raw["comparisons"]:
        x,y=map(arm_name,(c["X"],c["Y"]))
        variant={"primary":"primary","f16q":"f16_query","f16_query":"f16_query"}[c["variant"]]
        metric=c["metric"]
        row=dict(dataset=c["dataset"],workload=c["workload"],family=c["family"],
                 gold_variant=variant,comparison=[x,y,metric],
                 label=sorted(c["labels"]),analysis_label="primary" if variant=="primary" else "sensitivity (A9.6c)",
                 attained_share=c["attained_share"],upper_bound_batches=bound_lists(c["upper_bound_batches"],x,y),
                 metrics={metric:{k:c.get(k) for k in ("R","ci95","ci_bonferroni","decision","resamples_not_reached")}})
        row["metrics"][metric]["decision_before_bound_rule"] = c.get("decision_before_bound_rule")
        row["metrics"][metric]["decision"] = decision_wording(row["metrics"][metric]["decision"])
        rows.append(row)
    return dict(manifest_sha256=INPUT_SHA,comparisons=rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("kind",choices=("independent","peer"))
    p.add_argument("source",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    if a.output.exists():
        raise ValueError("output exists")
    raw=json.loads(a.source.read_bytes())
    normalized=independent(raw) if a.kind=="independent" else peer(raw)
    a.output.write_text(json.dumps(normalized,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
