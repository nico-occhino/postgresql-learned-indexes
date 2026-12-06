"""F-PG 100K rehearsal config (validation panels only): pinned inputs, the author-approved grids of 6 December 2026.

    make_fpg_rehearsal_config.py ROOT OUTPUT WORKLOAD ARM [SETS]   (SETS: "+"-separated subset of the workload's sets)

One job per (workload, arm) (24 h rule); every job replays the full 100K stream of its workload.
"""
import json
from pathlib import Path
import runpy
import sys

root, output, workload, arm = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]
raw_sets = sys.argv[5] if len(sys.argv) > 5 else ""
if "," in raw_sets:
    raise SystemExit("SETS must be +-separated (qsub -v and singularity --env split on commas)")
sets = [x for x in raw_sets.split("+") if x]
DLI = [1000, 2000, 3500, 5000, 7000, 10000, 14000, 20000, 28000, 40000, 50000, 56000, 80000, 113000, 160000,
       226000, 320000, 2000000]
HNSW = [30, 45, 64, 90, 128, 181, 256, 362, 512, 724, 1000]
LISTS = 100  # round(sqrt(10,000 rows at the first build of the 100K plans))


def probes(lists):
    out, p = [], 1
    while p < lists:
        out.append(p)
        p *= 2
    return out + [lists]


if workload not in ("W1", "W2") or arm not in ("e1", "dli_best", "hnsw", "ivfflat", "cli", "ccli"):
    raise SystemExit("workload must be W1|W2 and arm e1|dli_best|hnsw|ivfflat|cli|ccli")
# The pinned paths and hashes are the timing config's; it is loaded by file (it sits next to this script, in the
# source tree and in the stage), so no package import is needed when the job runs this file directly.
sys.argv = [sys.argv[0], str(root), str(output)]
runpy.run_path(str(Path(__file__).with_name("make_fpg_timing_config.py")), run_name="__main__")
config = json.loads(output.read_text())
for key in ("projection_only", "timing_batches", "timing_queries"):
    config.pop(key, None)
config.update(rehearsal=True, workloads=[workload], arms=[arm], ivfflat_lists=LISTS,
              grids={"e1": DLI, "dli_best": DLI, "hnsw": HNSW, "ivfflat": probes(LISTS),
                     # CLI / C-CLI (author decision of 6 December 2026): proposed, the DLI candidate grid (same work
                     # unit: visible candidates); confirmed at the F-PG freeze.
                     "cli": DLI, "ccli": DLI})
if sets:
    config["sets"] = sets
output.write_text(json.dumps(config, indent=2) + "\n")
