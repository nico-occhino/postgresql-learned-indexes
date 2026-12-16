"""D-PG run config: pinned inputs and grids.

    make_dpg_config.py ROOT OUTPUT ARM MODE [PART]   (MODE: gate | mpg-build | mpg-base | main; PART "start-end")

gate: the two-node feasibility job on the shared 100K W1 validation plan; all 21 batches replayed, the 64 validation
queries evaluated at snapshots 0, 10 and 20. Grids are the author-approved F-PG grids of 6 December 2026 (DLI-best;
CLI and C-CLI use the same candidate grid, provisionally: their D-PG grid is fixed at the D-PG freeze; HNSW ef).
They are not selected from any observation. Primary configs are added at the D-PG freeze.
"""
import json
from pathlib import Path
import sys

root, output, arm, mode = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]
part = sys.argv[5] if len(sys.argv) > 5 else ""
CANDIDATES = [1000, 2000, 3500, 5000, 7000, 10000, 14000, 20000, 28000, 40000, 50000, 56000, 80000, 113000, 160000,
              226000, 320000, 2000000]
HNSW = [30, 45, 64, 90, 128, 181, 256, 362, 512, 724, 1000]
if mode == "gate" and arm not in ("dli_best", "hnsw", "cli", "ccli"):
    raise SystemExit("gate arms: dli_best|hnsw|cli|ccli")
if mode in ("mpg-build", "mpg-base") and arm not in ("e1", "dli_best", "ivfflat", "hnsw", "cli", "ccli"):
    raise SystemExit("M-PG arms: e1|dli_best|ivfflat|hnsw|cli|ccli")
if mode == "main" and arm not in ("dli_best", "hnsw", "cli", "ccli"):
    raise SystemExit("D-PG main arms: dli_best|hnsw|cli|ccli")
if mode not in ("gate", "mpg-build", "mpg-base", "main"):
    raise SystemExit("MODE must be gate, mpg-build, mpg-base or main")
if (mode == "main") != bool(part):
    raise SystemExit("PART (query range start-end) is required for, and only for, main")
LISTS_1M = 316  # round(sqrt(100,000 rows at the first build of the 1M W1 plan))
smoke = root / "a10-20261202/smoke/a10-smoke-4c4db9a5e2b2-26219235.pbs-m1.metacentrum.cz"
config = {
    "mode": mode,
    "plan": {"path": str(smoke / "plan-W1/plan.json"),
             "sha256": "99bba940031e67d58d18855c63d80a53dd42b5d9a1620464188b78460631ba8d"},
    "corpus": str(root / "results/sisap23-matched-final-20261028-01/corpus.f16le"),
    "corpus_sha256": "f5868d6e002a6e73aea47491ee040a70a151406fe9e4552292428e2bfe0616e5",
    "arm": arm, "grid": HNSW if arm == "hnsw" else CANDIDATES,
    "set": "val", "eval_batches": [0, 10, 20], "threads": 4,
}
if mode == "mpg-build":
    # M-PG build (A10.2 design): the 1M W1 primary plan (seed 20261201) to batch 20, unlimited memory, the test panel
    # evaluated at batch 20 only; the knob is chosen afterwards from these rows (smallest grid point with mean G1
    # recall >= 0.90) and the stopped data directory is the snapshot.
    probes = [1, 2, 4, 8, 16, 32, 64, 128, 256, LISTS_1M]
    config.update(plan={"path": str(root / "final-benchmark-20261126/plans/W1-20261201/plan.json"),
                        "sha256": "b152106545873b531529d951847a6a6b85cda5afa8148c2f8e2fdfbe0a5d34a6"},
                  grid={"hnsw": HNSW, "ivfflat": probes}.get(arm, CANDIDATES), set="test", eval_batches=[20],
                  ivfflat_lists=LISTS_1M)
if mode == "mpg-base":
    # M-PG base (A10.7 design): the 100K smoke W1 plan, validation panel at batch 20, full memory; its snapshots are
    # evaluated at full memory and B is the largest peak anonymous + shared memory over the arms.
    config.update(grid={"hnsw": HNSW, "ivfflat": [1, 2, 4, 8, 16, 32, 64, 100]}.get(arm, CANDIDATES),
                  eval_batches=[20], ivfflat_lists=100)
if mode == "main":
    # D-PG main (author authorised 7 December 2026), mirroring Qdrant A10.3: the 1M W1 primary plan (seed 20261201),
    # the 1,000-query test panel, batches 1-20, the full grid; a part evaluates test queries [start, end) and replays
    # the whole stream. Parts are merged per batch before the knob is chosen.
    start, end = (int(x) for x in part.split("-"))
    if not 0 <= start < end <= 1000:
        raise SystemExit("PART must satisfy 0 <= start < end <= 1000")
    config.update(plan={"path": str(root / "final-benchmark-20261126/plans/W1-20261201/plan.json"),
                        "sha256": "b152106545873b531529d951847a6a6b85cda5afa8148c2f8e2fdfbe0a5d34a6"},
                  set="test", eval_batches=list(range(1, 21)), query_start=start, query_end=end)
if (Path(__file__).resolve().parent / "page_reuse").exists():  # sealed stage marker, M-PG rebuilds only
    if mode != "mpg-build" or arm not in ("e1", "dli_best"):
        raise SystemExit("page reuse applies only to DLI M-PG builds")
    config["page_reuse"] = True
output.write_text(json.dumps(config, indent=2) + "\n")
