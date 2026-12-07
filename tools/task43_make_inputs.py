"""Build the Task 4.3 input lists (one entry per window or part) for both analyzers.

    python3 -I task43_make_inputs.py fpg A10_DIR OUTPUT.json        (all windows listed in fpg-primary-wave*-submissions.tsv)
    python3 -I task43_make_inputs.py dpg A10_DIR OUTPUT.json        (the 25 D-PG main parts)
    python3 -I task43_make_inputs.py mpg A10_DIR OUTPUT.json        (the six 1M builds; capped evaluations once they exist)

Each entry names its job, cell and path ($ROOT-relative) and the SHA-256 of its SHA256SUMS. A run is listed only if it
completed (driver_complete.json present, SHA256SUMS verified, no FAILED.json); every other submitted job is listed under
"not_admitted" with the reason, so a partial list is visible as partial. The analysis runs only on a complete list.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

DPG_PARTS = ([("dli_best", 1, q) for q in ("0-250", "250-500", "500-750", "750-1000")] +
             [("dli_best", s, f"{i * 125}-{i * 125 + 125}") for s in (2, 4) for i in range(8)] +
             [("hnsw", 1, "0-1000")] + [("hnsw", s, q) for s in (2, 4) for q in ("0-500", "500-1000")])
DPG_FIRST_JOB = 26377786
MPG_BUILDS = {"e1": 26375533, "dli_best": 26375534, "ivfflat": 26375535, "hnsw": 26375536, "cli": 26375537,
              "ccli": 26375538}


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def verify(d):
    """None if the run directory is complete and its SHA256SUMS verifies, else the reason."""
    if not d.is_dir():
        return "no output directory"
    if list(d.rglob("FAILED.json")):
        return "FAILED.json present"
    if not list(d.rglob("driver_complete.json")):
        return "not complete"
    sums = d / "SHA256SUMS"
    if not sums.exists():
        return "no SHA256SUMS"
    for line in sums.read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        f = d / name.strip().lstrip("*").removeprefix("./")
        if not f.exists() or sha(f) != digest:
            return "checksum mismatch: " + name
    return None


def rel(d, root):
    return "$ROOT/" + str(d.relative_to(root))


def one(a10, pattern):
    hits = sorted(a10.glob(pattern))
    return hits[0] if len(hits) == 1 else None


def main():
    study, a10, output = sys.argv[1], Path(sys.argv[2]).resolve(), Path(sys.argv[3])
    root = a10.parent
    runs, missing = [], []

    def add(entry, d):
        reason = verify(d) if d else "no output directory"
        if reason:
            missing.append({**entry, "reason": reason})
        else:
            runs.append({**entry, "dir": rel(d, root), "sha256sums_sha256": sha(d / "SHA256SUMS")})

    if study == "fpg":
        for tsv in sorted(a10.glob("fpg-primary-wave*-submissions.tsv")):
            for line in tsv.read_text().splitlines():
                job, wl, arm, sets, first, last, q = line.split("\t")
                q = "" if q == "-" else q
                d = one(a10, f"fpg-primary-{wl}-{arm}-{sets}-b{first}-{last}{'-q' + q if q else ''}-{job}")
                add({"workload": wl, "arm": arm, "sets": sets.split("+"), "first": int(first), "last": int(last),
                     "queries": q.replace("-", ":") if q else "all", "job": job}, d)
    elif study == "dpg":
        for i, (arm, S, q) in enumerate(DPG_PARTS):
            job = f"{DPG_FIRST_JOB + i}.pbs-m1.metacentrum.cz"
            d = one(a10, f"dpg-main-S{S}-{arm}-q{q}-{job}")
            add({"arm": arm, "S": S, "queries": q.replace("-", ":"), "job": job}, d)
    elif study == "mpg":
        for arm, n in MPG_BUILDS.items():
            add({"kind": "build", "arm": arm, "job": f"{n}.pbs-m1.metacentrum.cz"},
                one(a10, f"dpg-mpg-build-S1-{arm}-{n}.pbs-m1.metacentrum.cz"))
    else:
        raise SystemExit("study must be fpg, dpg or mpg")
    out = {"study": study, "complete": not missing, "not_admitted": missing}
    out.update({"builds": runs, "evals": []} if study == "mpg" else {"runs": runs})
    with output.open("x") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    print(json.dumps({"study": study, "admitted": len(runs), "not_admitted": len(missing)}))


if __name__ == "__main__":
    main()
