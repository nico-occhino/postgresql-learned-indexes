"""Build the Task 4.3 input lists (one entry per window or part) for both analyzers.

    python3 -I task43_make_inputs.py fpg A10_DIR OUTPUT.json        (all windows of every fpg-primary-*-submissions.tsv: waves, continuations, resumes, reruns)
    python3 -I task43_make_inputs.py dpg A10_DIR OUTPUT.json        (the 25 D-PG main parts)
    python3 -I task43_make_inputs.py dpg-rerun A10_DIR OUTPUT.json  (the 25 single-cluster rerun parts)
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
# Recorded reruns that replace a part (26377809 failed at start on zenon12; 26395824 admitted under the dated
# stop-check note of 9 December 2026).
DPG_REPLACED = {26377809: 26395824}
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


def verify_sums(d):
    sums = d / "SHA256SUMS"
    if not sums.exists():
        return "no SHA256SUMS"
    for line in sums.read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        f = d / name.strip().lstrip("*").removeprefix("./")
        if not f.exists() or sha(f) != digest:
            return "checksum mismatch: " + name
    return None


def mpg_eval_reason(d):
    """None if an M-PG evaluation directory is complete: SHA256SUMS verified and its consistency gate passed."""
    if not d or not d.is_dir():
        return "no output directory"
    reason = verify_sums(d)
    if reason:
        return reason
    if not json.loads((d / "eval" / "gate.json").read_text()).get("pass"):
        return "consistency gate failed"
    return None


def rel(d, root):
    return "$ROOT/" + str(d.relative_to(root))


def one(a10, pattern):
    hits = sorted(a10.glob(pattern))
    return hits[0] if len(hits) == 1 else None


FPG_BATCHES = range(0, 21)
# Recorded F-PG reruns that replace a window (manifest): 26400002 (failed at start on zenon12) -> 26408827;
# 26399984 (hung on adan41 for 34 h with no output after 8 December 23:26 UTC; qdel refused, node unreachable) -> 26437703.
# Gate-stopped and walltime-cut windows are not replaced: their completed prefix is admitted and a resume covers the rest.
FPG_REPLACED = {26400002: 26408827, 26399984: 26437703}


def fpg_coverage(runs, planned=(), panel_size=None):
    """Per cell (workload, arm, sets), every batch 0..20 must be covered by admitted windows whose query ranges tile
    one range from 0 with no gap or overlap (a window of all queries covers it alone)."""
    cells, problems = {tuple(c): {} for c in planned}, []
    for r in runs:
        lo, hi = map(int, r["batches"].split(":"))
        key = (r["workload"], r["arm"], "+".join(r["sets"]))
        for b in range(lo, hi):
            cells.setdefault(key, {}).setdefault(b, []).append(r["queries"])
    for key, by_batch in sorted(cells.items()):
        ends = set()
        for b in FPG_BATCHES:
            qs = by_batch.get(b, [])
            if not qs:
                problems.append({"cell": list(key), "batch": b, "problem": "not covered"})
            elif "all" in qs:
                if len(qs) > 1:
                    problems.append({"cell": list(key), "batch": b, "problem": "covered twice", "queries": qs})
                ends.add("all")
            else:
                spans = sorted(tuple(map(int, q.split(":"))) for q in qs)
                at = 0
                for a, z in spans:
                    if a != at or z <= a:
                        problems.append({"cell": list(key), "batch": b, "problem": "query gap or overlap",
                                         "queries": qs})
                        break
                    at = z
                if panel_size is not None and at != panel_size:
                    problems.append({"cell": list(key), "batch": b, "problem": "truncated panel"})
                ends.add(at)
        numeric = {e for e in ends if e != "all"}
        if "all" in ends and len(numeric) == 1:
            ends = {"all"}  # query-range parts tile [0, n) and the whole-panel windows cover the same n queries
        if len(ends) > 1:
            problems.append({"cell": list(key), "problem": "query ranges end differently across batches",
                             "ends": sorted(map(str, ends))})
        extra = sorted(set(by_batch) - set(FPG_BATCHES))
        if extra:
            problems.append({"cell": list(key), "problem": "batches outside 0..20", "batches": extra})
    return {"cells": len(cells), "problems": problems}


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

    def fpg_batches(d, first, last):
        """(batch range "lo:hi", kind) admitted for an F-PG window, or (None, reason)."""
        if not d or not d.is_dir():
            return None, "no output directory"
        runs = [p for p in (d / "run").iterdir() if p.is_dir()] if (d / "run").is_dir() else []
        evaluated = sorted(json.loads(l)["batch"] for r in runs for l in (r / "runtime.jsonl").open()
                           if not json.loads(l).get("replay_only")) if runs else []
        if list(d.rglob("driver_complete.json")):
            kind = "complete"
        elif (d / "RECOVERY.json").exists():
            kind = "walltime (recovered)"
            if json.loads((d / "RECOVERY.json").read_text())["admitted_batches"] != evaluated:
                return None, "recovery record differs from the runtime ledger"
        elif list(d.rglob("FAILED.json")):
            kind = "gate-stopped (batches before the stop)"
        else:
            return None, "not complete"
        if not evaluated:
            return None, kind + ", no completed batch"
        if evaluated != list(range(first, evaluated[-1] + 1)) or evaluated[-1] > last:
            return None, "completed batches are not the window's prefix"
        return f"{first}:{evaluated[-1] + 1}", kind

    if study in ("fpg", "fpg-sens"):
        replaced = {str(j) for j in FPG_REPLACED}
        ledgers = sorted(a10.glob("fpg-primary-*-submissions.tsv"))
        if study == "fpg-sens":
            ledgers.append(a10 / "fpg-sens-vacuum-submissions.tsv")
        for tsv in ledgers:
            control = tsv.name == "fpg-sens-vacuum-submissions.tsv"
            prefix = "fpg-sens-vacuum" if control else "fpg-primary"
            for line in tsv.read_text().splitlines():
                job, wl, arm, sets, first, last, q = line.split("\t")
                if control:
                    if wl != "W2" or arm not in ("hnsw", "ivfflat"):
                        raise ValueError("unexpected control window")
                    q = "-"  # final column is requested walltime
                elif study == "fpg-sens" and (wl, arm) != ("W2", "dli_best"):
                    continue
                q = "" if q == "-" else q
                d = one(a10, f"{prefix}-{wl}-{arm}-{sets}-b{first}-{last}{'-q' + q if q else ''}-{job}")
                entry = {"workload": wl, "arm": arm, "sets": sets.split("+"), "first": int(first), "last": int(last),
                         "queries": q.replace("-", ":") if q else "all", "job": job}
                entry["list"] = tsv.name
                if job.split(".")[0] in replaced:
                    missing.append({**entry, "reason": f"replaced by recorded rerun {FPG_REPLACED[int(job.split('.')[0])]}",
                                    "replaced": True})
                    continue
                span, kind = fpg_batches(d, int(first), int(last))
                if control and d and any(d.rglob("FAILED.json")):
                    raise ValueError(f"control gate failed {job}")
                if span is None:
                    missing.append({**entry, "reason": kind})
                    continue
                sums_reason = verify_sums(d)
                if sums_reason:
                    missing.append({**entry, "reason": sums_reason})
                    continue
                runs.append({**entry, "batches": span, "completion": kind, "dir": rel(d, root),
                             "sha256sums_sha256": sha(d / "SHA256SUMS")})
    elif study == "dpg":
        for i, (arm, S, q) in enumerate(DPG_PARTS):
            job = f"{DPG_REPLACED.get(DPG_FIRST_JOB + i, DPG_FIRST_JOB + i)}.pbs-m1.metacentrum.cz"
            d = one(a10, f"dpg-main-S{S}-{arm}-q{q}-{job}")
            add({"arm": arm, "S": S, "queries": q.replace("-", ":"), "job": job}, d)
    elif study == "dpg-rerun":
        # D-PG single-cluster rerun (dated note of 9 December 2026): one entry per rerun part, from
        # dpg-main-rerun-submissions.tsv (job, arm, S, queries); checked against the original list (dpg).
        for line in (a10 / "dpg-main-rerun-submissions.tsv").read_text().splitlines():
            job, arm, S, q = line.split("\t")[:4]
            job = job.split(".")[0] + ".pbs-m1.metacentrum.cz"
            d = one(a10, f"dpg-main-S{S}-{arm}-q{q}-{job}")
            add({"arm": arm, "S": int(S), "queries": q.replace("-", ":"), "job": job, "placement": "group=cluster"}, d)
    elif study == "mpg":
        for arm, n in MPG_BUILDS.items():
            add({"kind": "build", "arm": arm, "job": f"{n}.pbs-m1.metacentrum.cz"},
                one(a10, f"dpg-mpg-build-S1-{arm}-{n}.pbs-m1.metacentrum.cz"))
        base, evals = [], []
        for arm, n, knob in (("e1", 26396385, 28000), ("dli_best", 26396388, 20000), ("ivfflat", 26396391, 8),
                             ("hnsw", 26396392, 30), ("cli", 26396393, 20000), ("ccli", 26396395, 7000)):
            d = one(a10, f"mpg-eval-{arm}-k{knob}-{n}.pbs-m1.metacentrum.cz")
            entry = {"kind": "base_full_memory", "arm": arm, "knob": knob, "job": f"{n}.pbs-m1.metacentrum.cz"}
            reason = mpg_eval_reason(d)
            (missing.append({**entry, "reason": reason}) if reason else
             base.append({**entry, "dir": rel(d, root), "sha256sums_sha256": sha(d / "SHA256SUMS")}))
        for line in (a10 / "mpg-capped-submissions.tsv").read_text().splitlines():
            job, arm, knob, f, mib, limit = line.split("\t")
            d = one(a10, f"mpg-eval-{arm}-k{knob}-cap{limit}-{job}")
            entry = {"kind": "capped", "arm": arm, "knob": int(knob), "f": float(f), "budget_mib": int(mib),
                     "budget_bytes": int(limit), "job": job}
            reason = mpg_eval_reason(d)
            (missing.append({**entry, "reason": reason}) if reason else
             evals.append({**entry, "dir": rel(d, root), "sha256sums_sha256": sha(d / "SHA256SUMS")}))
    else:
        raise SystemExit("study must be fpg, fpg-sens, dpg, dpg-rerun or mpg")
    blocking = [m for m in missing if not m.get("replaced")]
    out = {"study": study, "complete": not blocking, "not_admitted": missing}
    if study in ("fpg", "fpg-sens"):
        out["coverage"] = fpg_coverage(runs, {(m["workload"], m["arm"], "+".join(m["sets"])) for m in missing},
                                       1000 if study == "fpg-sens" else None)
        if study == "fpg-sens":
            expected = {(arm, "test_ind_" + s) for arm in ("hnsw", "ivfflat", "dli_best")
                        for s in ("1", "0.3", "0.1", "0.03", "0.01")}
            if expected != {(r["arm"], name) for r in runs for name in r["sets"]}:
                out["coverage"]["problems"].append({"problem": "unexpected or missing W2 cells"})
        out["complete"] = not blocking and not out["coverage"]["problems"]
    out.update({"builds": runs, "base": base, "evals": evals} if study == "mpg" else {"runs": runs})
    with output.open("x") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    print(json.dumps({"study": study, "admitted": len(runs), "not_admitted": len(missing)}))


if __name__ == "__main__":
    main()
