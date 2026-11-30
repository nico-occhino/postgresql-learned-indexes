"""Paired-bootstrap confidence intervals for the accepted static 10M PostgreSQL run.

Offline reanalysis of job 25751324's per-query ``results.csv`` (no new run). Packed
query IDs 21-60 are validation rows 1000-1039 and 61-140 are test rows 2000-2079.
Recall is measured against the run's own exact SQL top-30, as in the accepted report.
For each method/effort on the test panel: mean Recall@10/@30 and median latency with
95% bootstrap CIs (10,000 resamples over queries, seed 20261122), plus paired recall
differences for the report's post-hoc 0.95/0.92 points.
"""
import argparse
import csv
from collections import defaultdict
import json
from pathlib import Path

import numpy as np

TEST = range(61, 141)
RESAMPLES, SEED = 10_000, 20261122
PAIRS = [(("lmi", "64"), ("ivfflat", "32")), (("lmi", "64"), ("hnsw", "320")), (("hnsw", "320"), ("ivfflat", "32"))]


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("results", type=Path)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    runs = defaultdict(dict)
    for r in csv.DictReader(a.results.open()):
        runs[r["method"], r["effort"]][int(r["qid"])] = (float(r["ms"]), [int(x) for x in r["ids"].strip("{}").split(",")])
    exact = runs["exact", "0"]
    qids = [q for q in TEST]
    for key, rows in runs.items():
        if set(qids) - set(rows):
            raise ValueError(f"{key} lacks test queries")
    idx = np.random.default_rng(SEED).integers(0, len(qids), size=(RESAMPLES, len(qids)))

    def per_query(key):
        r10 = np.array([len(set(runs[key][q][1][:10]) & set(exact[q][1][:10])) / 10 for q in qids])
        r30 = np.array([len(set(runs[key][q][1][:30]) & set(exact[q][1][:30])) / 30 for q in qids])
        ms = np.array([runs[key][q][0] for q in qids])
        return r10, r30, ms

    def ci(values, stat=np.mean):
        boot = stat(values[idx], axis=1)
        return [float(stat(values)), *np.percentile(boot, [2.5, 97.5]).round(5).tolist()]

    out = {"source": "/".join(a.results.resolve().parts[-4:]), "test_queries": len(qids), "resamples": RESAMPLES, "seed": SEED,
           "methods": {}, "paired_recall30_differences": {}}
    for key in sorted(runs, key=lambda k: (k[0], int(k[1]))):
        r10, r30, ms = per_query(key)
        out["methods"][f"{key[0]}:{key[1]}"] = {"recall10": ci(r10), "recall30": ci(r30), "p50_ms": ci(ms, np.median)}
    for left, right in PAIRS:
        d = per_query(left)[1] - per_query(right)[1]
        out["paired_recall30_differences"][f"{left[0]}:{left[1]} - {right[0]}:{right[1]}"] = ci(d)
    text = json.dumps(out, indent=2)
    if a.out:
        a.out.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
