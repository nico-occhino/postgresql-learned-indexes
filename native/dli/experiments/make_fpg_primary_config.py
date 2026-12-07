"""F-PG primary config (test panels, after the author's F-PG freeze): pinned 1M plans, approved grids, one window.

    make_fpg_primary_config.py ROOT OUTPUT WORKLOAD ARM SETS FIRST LAST [QRANGE]  (SETS=val: the 1M timing run, W1)
QRANGE "start-end": a query-range part (amendment of 7 December 2026, for cells whose batch exceeds a 24 h window).
SETS: "+"-separated test sets of the workload (e.g. test_ind_1+test_ind_0.3); FIRST..LAST: the evaluated batch window
(amendment of 7 December 2026: the prefix is replayed without evaluation; windows are merged per batch in analysis).
"""
import json
from pathlib import Path
import sys

root, output, workload, arm, raw_sets, first, last = sys.argv[1:8]
root, output, first, last = Path(root), Path(output), int(first), int(last)
qrange = sys.argv[8] if len(sys.argv) > 8 and sys.argv[8] else ""
DLI = [1000, 2000, 3500, 5000, 7000, 10000, 14000, 20000, 28000, 40000, 50000, 56000, 80000, 113000, 160000,
       226000, 320000, 2000000]
HNSW = [30, 45, 64, 90, 128, 181, 256, 362, 512, 724, 1000]
LISTS = 316  # round(sqrt(100,000 rows at the first build of the 1M plans))
PLANS = {"W1": "11e06ea47b2d8cefc30118d4bf5ba8b83c8448b1113f9643b8729082dbc1a907",
         "W2": "712b93569570169bffeaa1de0bb8c056b1e5f66522c3cfeafbffa7d0a277b05e"}
if workload not in PLANS or arm not in ("e1", "dli_best", "hnsw", "ivfflat", "cli", "ccli"):
    raise SystemExit("workload W1|W2, arm e1|dli_best|hnsw|ivfflat|cli|ccli")
if "," in raw_sets:
    raise SystemExit("SETS must be +-separated")
sets = [x for x in raw_sets.split("+") if x]
timing = sets == ["val"]  # 1M timing (before the freeze): the unfiltered validation set as s = 1, W1 only
if timing and workload != "W1":
    raise SystemExit("the 1M timing run uses W1")
if not timing and (not sets or any(not s.startswith(("test_ind_", "test_cor_")) for s in sets)):
    raise SystemExit("primary sets are test panels (or SETS=val for the 1M timing run)")
if not 0 <= first <= last <= 20:
    raise SystemExit("window must satisfy 0 <= FIRST <= LAST <= 20")
part = {}
if qrange:
    if timing:
        raise SystemExit("query-range parts are for test panels")
    q0, q1 = (int(x) for x in qrange.split("-"))
    if not 0 <= q0 < q1 <= 1000:
        raise SystemExit("QRANGE must satisfy 0 <= start < end <= 1000")
    part = {"query_start": q0, "query_end": q1}
probes, p = [], 1
while p < LISTS:
    probes.append(p)
    p *= 2
config = {
    ("timing_1m" if timing else "primary"): True,
    "corpus": str(root / "results/sisap23-matched-final-20261028-01/corpus.f16le"),
    "corpus_sha256": "f5868d6e002a6e73aea47491ee040a70a151406fe9e4552292428e2bfe0616e5",
    "plans": {workload: {"path": str(root / "a10-20261202/plans" / workload / "plan.json"), "sha256": PLANS[workload]}},
    "workloads": [workload], "arms": [arm], **({} if timing else {"sets": sets}),
    "eval_batches": list(range(first, last + 1)),
    "ivfflat_lists": LISTS, **part,
    "grids": {"e1": DLI, "dli_best": DLI, "cli": DLI, "ccli": DLI, "hnsw": HNSW, "ivfflat": probes + [LISTS]},
}
output.write_text(json.dumps(config, indent=2) + "\n")
