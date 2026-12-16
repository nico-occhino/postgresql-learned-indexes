"""Windows of the A9 metric follow-up and the page-reuse check, 16 December 2026.

Hours are planning upper values from the measured A9 windows. A request is 1.5 times the plan.
"""
import json
import math
import sys

A9_ARMS = ("e1", "dli_best", "slmi4", "hnsw")
AGNEWS, LLAMA = "agnews-mxbai-1024-euclidean", "llama-128-ip"


def window(study, dataset, workload, arm, lo, hi, hours, **extra):
    name = f"{study}-{dataset}-{workload}-{arm}-b{lo}-{hi}" + "".join(f"-{v}" for v in extra.values())
    return dict(id=name, study=study, dataset=dataset, workload=workload, arm=arm, seed=20261206, panel="test",
                batches=f"{lo}:{hi}", queries="0:1000" if study == "a9m" else "0:250", hours=hours,
                request_h=max(4, math.ceil(1.5 * hours)), **extra)


def split(dataset, workload, arm):
    if dataset == LLAMA:
        return [(0, 21, 6)]
    if workload == "W2":
        return [(0, 10, 10), (10, 21, 12)]
    if arm == "hnsw":
        return [(0, 10, 9), (10, 14, 9), (14, 17, 8), (17, 19, 7), (19, 21, 7)]
    late = [(18, 19, 9), (19, 20, 9)] if arm == "slmi4" else [(18, 20, 10)]
    return [(0, 5, 6), (5, 9, 9), (9, 12, 10), (12, 14, 9), (14, 16, 10), (16, 18, 11), *late, (20, 21, 9)]


def make():
    jobs = [window("a9m", d, w, a, *s) for d in (LLAMA, AGNEWS) for w in ("W1", "W2") for a in A9_ARMS
            for s in split(d, w, a)]
    jobs += [window("reuse", "arxiv-nomic-768-normalized", w, a, 0, 21, 8, order=o)
             for w in ("W1", "W2") for a in ("e1", "dli_best") for o in ("off-on", "on-off")]
    if len({j["id"] for j in jobs}) != len(jobs) or any(j["hours"] > 12 or j["request_h"] > 22 for j in jobs):
        raise ValueError("unsafe plan")
    return jobs


if __name__ == "__main__":
    plan = make()
    if len(sys.argv) > 1:
        open(sys.argv[1], "x").write(json.dumps(plan, indent=1, sort_keys=True) + "\n")
    for study in ("a9m", "reuse"):
        rows = [j for j in plan if j["study"] == study]
        print(study, len(rows), "windows", sum(j["hours"] for j in rows), "planned hours")
