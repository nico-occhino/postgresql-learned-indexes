"""Build the hash-pinned input directory for the temporal DLI quality phase.

Sources:
* the canonical SISAP23 query file used by the PostgreSQL static campaign
  (Float32, source rows 20-9999, SHA-256 1693d873...);
* the Qdrant Emma-path cohort gold (official SISAP23 top-30, 1-based IDs).

The derived cohort query files must reproduce the Qdrant Emma-path files
bit for bit (hashes pinned below), so both engines answer identical queries.
``--smoke`` builds a small cohort without official gold for prefix runs, where
only the PostgreSQL exact SQL reference is meaningful.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

QUERY_FILE_SHA256 = "1693d873816217cbcca29dba031443497c0158372c8b622428aa11f3ae4ef992"
QUERY_FILE_FIRST_ROW = 20
DIMENSIONS = 768
BUDGETS_10M = [10000, 20000, 40000, 57000, 80000, 113000, 160000, 226000, 320000, 640000]
# research/dli/emma_path in nico-occhino/qdrant; continuation-42/inputs-10m/SHA256SUMS.
EMMA = {
    "val": {"rows": [900, 932],
            "queries_sha256": "490ff00be49561b72e5967904cd97333e2bcb9351b1e0a1256422d80c0357107",
            "gold_sha256": "20b8f63eeed1d408d50bff4c16252adea13e70e579e9aacf67b8851f949535cf"},
    "test": {"rows": [9000, 9256],
             "queries_sha256": "cc3d59d29afae4e6af2d64940f5163f7bc6dd39ac785feb6d3e4baed4394e19d",
             "gold_sha256": "6cb69bc2f3aea46d957f77f8484fc9f6156ac0c1415797db6c8ab8eca42a37b0"},
}
WARMUP_ROWS = [20, 40]


def digest(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("queries", type=Path, help="canonical Float32 query file, source rows 20-9999")
    p.add_argument("out", type=Path)
    p.add_argument("--gold-dir", type=Path, help="directory with val.gold.u64 and test.gold.u64 (official)")
    p.add_argument("--smoke", action="store_true", help="8 queries per cohort, no official gold, 3 budgets")
    a = p.parse_args()
    if digest(a.queries) != QUERY_FILE_SHA256:
        raise SystemExit("query file does not match the canonical PostgreSQL query pin")
    if not a.smoke and a.gold_dir is None:
        p.error("--gold-dir is required unless --smoke")
    q = np.fromfile(a.queries, "<f4").reshape(-1, DIMENSIONS)
    a.out.mkdir()
    manifest = {"scope": "temporal DLI quality phase inputs", "dimensions": DIMENSIONS,
                "query_source_sha256": QUERY_FILE_SHA256, "smoke": a.smoke,
                "budgets": [1000, 4000, 16000] if a.smoke else BUDGETS_10M,
                "gold_semantics": None if a.smoke else
                "official SISAP23 Float64 top-30 over the source vectors, 1-based IDs (Qdrant Emma path)",
                "cohorts": [], "sha256": {}}
    for name, spec in EMMA.items():
        first, end = spec["rows"]
        if a.smoke:
            end = first + 8
        x = np.ascontiguousarray(q[first - QUERY_FILE_FIRST_ROW:end - QUERY_FILE_FIRST_ROW])
        qfile = f"{name}.queries.f32"
        x.tofile(a.out / qfile)
        if not a.smoke and digest(a.out / qfile) != spec["queries_sha256"]:
            raise SystemExit(f"{name} cohort does not reproduce the Qdrant Emma-path query file")
        cohort = {"set": name, "rows": [first, end], "queries": qfile}
        if not a.smoke:
            gfile = f"{name}.gold.u64"
            (a.out / gfile).write_bytes((a.gold_dir / gfile).read_bytes())
            if digest(a.out / gfile) != spec["gold_sha256"]:
                raise SystemExit(f"{name} gold does not match the Qdrant Emma-path gold")
            cohort["gold"] = gfile
        manifest["cohorts"].append(cohort)
    w0, w1 = WARMUP_ROWS
    np.ascontiguousarray(q[w0 - QUERY_FILE_FIRST_ROW:w1 - QUERY_FILE_FIRST_ROW]).tofile(a.out / "warmup.queries.f32")
    manifest["warmup"] = {"rows": WARMUP_ROWS, "queries": "warmup.queries.f32"}
    for f in sorted(a.out.iterdir()):
        manifest["sha256"][f.name] = digest(f)
    (a.out / "quality_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({k: manifest[k] for k in ("smoke", "budgets", "sha256")}, indent=2))


if __name__ == "__main__":
    main()
