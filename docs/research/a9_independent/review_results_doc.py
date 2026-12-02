"""Cross-check Appendix A's rounded estimator fields against independent output."""
import argparse
import json
import re
from pathlib import Path

DATASETS = {
    "imagenet": "imagenet-align-640-normalized",
    "arxiv": "arxiv-nomic-768-normalized",
    "landmark": "landmark-nomic-768-normalized",
    "coco": "coco-nomic-768-normalized",
    "dreams": "dreams",
    "agnews (L2)": "agnews-mxbai-1024-euclidean",
    "llama (IP)": "llama-128-ip",
}
FAMILIES = {"A.1 Family A9-A": "A9-A", "A.2 Family A9-B": "A9-B", "A.3 Family A9-C": "A9-C"}


def cells(line):
    return [part.strip() for part in line.strip().strip("|").split("|")]


def decision_cell(value):
    value = value.replace("**", "").strip()
    if value == "— (A7.5)":
        return None
    return value


def floats(value):
    return [float(x.strip()) for x in value.strip("[]").split(",")]


def displayed_equal(value, text):
    return f"{value:.3f}" == text.strip()


def audit(doc_path, result_path, raw_path):
    text = Path(doc_path).read_text()
    raw = json.loads(Path(result_path).read_text())
    source = json.loads(Path(raw_path).read_text())
    indexed = {}
    source_index = {}
    for c in source["comparisons"]:
        source_key=(c["dataset"],c["workload"],c["family"],c["gold_variant"],tuple(c["comparison"]))
        source_index[source_key]=c
    for c in raw["comparisons"]:
        key=(c["dataset"],c["workload"],c["family"],c["gold_variant"],tuple(c["comparison"]))
        if key in indexed:
            raise ValueError(f"duplicate independent comparison: {key}")
        indexed[key]=c

    in_appendix=False
    family=None
    header=None
    rows=[]
    for line in text.splitlines():
        if line.startswith("## Appendix A."):
            in_appendix=True
            continue
        if not in_appendix:
            continue
        if line.startswith("### "):
            family=FAMILIES.get(line[4:].strip())
            header=None
            continue
        if not line.startswith("|"):
            continue
        parts=cells(line)
        if len(parts) < 10 or parts[0].startswith("---"):
            continue
        if parts[0] == "Dataset":
            header=parts
            continue
        if header is None or family is None:
            continue
        row=dict(zip(header,parts))
        dataset_key=next((k for k in DATASETS if row["Dataset"].startswith(k)),None)
        if dataset_key is None:
            raise ValueError(f"unknown dataset label: {row['Dataset']}")
        variant={"primary":"primary","f16q":"f16_query"}[row["Variant"]]
        x,y=[v.strip() for v in row["X vs Y"].split(" vs ")]
        key=(DATASETS[dataset_key],row["W"],family,variant,(x,y,row["Metric"]))
        own=indexed.get(key)
        source_row=source_index.get(key)
        mismatch=[]
        if own is None:
            mismatch.append("missing independent row")
            metrics={}
            labels=[]
            bounds=[[],[]]
            share=None
        else:
            metric=own["metrics"][row["Metric"]]
            metrics=metric
            labels=own["label"]
            bounds=own["upper_bound_batches"]
            share=own["attained_share"]

        observed_r=row["R"]
        if own is not None and not displayed_equal(metrics.get("R"),observed_r):
            mismatch.append("R")
        if own is not None:
            for field, column in (("ci95","95% CI"),("ci_bonferroni","Bonferroni CI")):
                if [f"{v:.3f}" for v in metrics.get(field,[])] != [f"{v:.3f}" for v in floats(row[column])]:
                    mismatch.append(field)
        expected_decision=decision_cell(row["Decision"])
        if own is not None and expected_decision != metrics.get("decision"):
            mismatch.append("decision")
        note=row.get("Notes","")
        ub=re.search(r"UB (.*?):(\d+), (.*?):(\d+)",note)
        if ub:
            got={x:len(bounds[0]),y:len(bounds[1])}
            expected={ub.group(1):int(ub.group(2)),ub.group(3):int(ub.group(4))}
            if got != expected:
                mismatch.append("upper-bound batch counts")
        attained=re.search(r"attained (\d+)/(\d+)",note)
        if attained and own is not None:
            if abs(share-float(attained.group(1))/float(attained.group(2))) > 1e-12:
                mismatch.append("attained share")
        dropped=re.search(r"dropped resamples (\d+)",note)
        if dropped and own is not None:
            if metrics.get("resamples_not_reached") != int(dropped.group(1)):
                mismatch.append("dropped resamples")
        before=re.search(r"before A2: ([^;]+)",note)
        if before and own is not None and metrics.get("decision_before_bound_rule") != before.group(1).strip():
            mismatch.append("decision before A2")
        if "A7.5" in note and own is not None:
            if "incomplete, descriptive (A7.5)" not in labels:
                mismatch.append("A7.5 label")
            window=re.search(r"A7.5 \(batches (\d+)–(\d+)\)",note)
            if window and source_row is not None:
                expected=list(range(int(window.group(1)),int(window.group(2))+1))
                if source_row.get("joint_batches") != expected:
                    mismatch.append("A7.5 shared batch set")
        if "EXP" in note and own is not None:
            if "exploratory (C-CLI)" not in labels:
                mismatch.append("exploratory label")
        if "HW" in note and own is not None:
            if "work only against HNSW: never reported on its own (section 5.2)" not in labels:
                mismatch.append("HNSW caution label")
        if "f16q" in note and own is not None:
            if "sensitivity (A9.6c)" not in labels:
                mismatch.append("f16q sensitivity label")
        has_plain_tail="PU (" in note
        rows.append(dict(key=list(key[:4])+[list(key[4])],mismatch=mismatch,
                         plain_tail_note=has_plain_tail,
                         plain_tail_available=(own is not None and
                           own.get("plain_tail_fraction_by_batch") is not None)))

    if len(rows) != 150:
        raise ValueError(f"expected 150 appendix rows, found {len(rows)}")
    families={}
    for c in raw["comparisons"]:
        fam=c["family"]; variant=c["gold_variant"]
        if fam=="A9-A":
            families.setdefault(f"{fam}/{variant}",dict(rows=0,supported=0))
            item=families[f"{fam}/{variant}"]
            item["rows"]+=1
            if c["metrics"]["work"]["decision"]=="supported":
                item["supported"]+=1
    a9b={}
    for c in raw["comparisons"]:
        if c["family"]!="A9-B" or c["gold_variant"]!="primary":
            continue
        metric=c["comparison"][2]
        val=c["metrics"][metric]
        labels=c["label"]
        if "incomplete, descriptive (A7.5)" in labels:
            group="A7.5"
        elif val["decision"]=="descriptive (static arm unindexed)":
            group="static arm unindexed"
        elif val["decision"]=="descriptive":
            group="descriptive"
        elif val["decision"]=="not decidable (upper bound)":
            group="not decidable (UB)"
        else:
            group=val["decision"]
        a9b[group]=a9b.get(group,0)+1
    a9c={}
    for c in raw["comparisons"]:
        if c["family"]!="A9-C" or c["gold_variant"]!="primary":
            continue
        pair=" vs ".join(c["comparison"][:2])
        decision=c["metrics"]["work"]["decision"]
        labels=c["label"]
        if "incomplete, descriptive (A7.5)" in labels:
            group="A7.5"
        elif "descriptive (attainment below 80%)" in labels:
            group="descriptive"
        elif decision=="not decidable (upper bound)":
            group="not decidable (UB)"
        else:
            group=decision
        a9c.setdefault(pair,{})
        a9c[pair][group]=a9c[pair].get(group,0)+1
    tails=[r for r in rows if r["plain_tail_note"]]
    return dict(
        appendix_rows=len(rows),
        independent_rows=len(indexed),
        missing_rows=sum("missing independent row" in r["mismatch"] for r in rows),
        row_field_mismatches=[r for r in rows if r["mismatch"]],
        a9a_families=families,
        a9b_primary_counts=a9b,
        a9c_primary_counts=a9c,
        plain_tail_rows_with_notes=len(tails),
        plain_tail_rows_with_independent_values=sum(r["plain_tail_available"] for r in tails),
        independent_top_keys=sorted(raw.keys()),
        family_sizes=source["family_sizes"],
        family_a9_a_summary=source["family_A9_A"],
    )


def main():
    p=argparse.ArgumentParser()
    p.add_argument("doc",type=Path)
    p.add_argument("independent_normalized",type=Path)
    p.add_argument("independent_raw",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    result=audit(a.doc,a.independent_normalized,a.independent_raw)
    a.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ("row_field_mismatches","independent_top_keys")},indent=2))
    print("ROW_FIELD_MISMATCHES",len(result["row_field_mismatches"]))
    for row in result["row_field_mismatches"]:
        print(json.dumps(row,sort_keys=True))


if __name__=="__main__":
    main()
