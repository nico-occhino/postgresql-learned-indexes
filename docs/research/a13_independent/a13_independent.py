"""Independent A13 (100M) analysis from checksummed rows; written from PREREGISTRATION.md A13-A13.13 (with §4-§6, A2,
A3.3, A14.5 and C1), a13/A13_ENGINEERING.md (E-1 to E-9) and RESULTS_A13_SCALE_100M.md, never from the peer analysis
code (a13_analyze.py) nor from any A13 output. Updated 11 December 2026: window parts and their admission, exclusions
and replacements from Qdrant's a13/PBS_MANIFEST.json (`inputs` subcommand); E-9 (CLI and C-CLI latency timed only at
the W@0.90 point; a part that timed every budget is read at that point); A13.13 (CLI and C-CLI first-point W values
are A2 upper bounds, handled by the general A2 rule). Row formats: work rows and ledgers as in the A13 parity and pilot
runs; the timed-row file (`timed_rows.jsonl`, same fields as the work rows plus `elapsed_ns`) is not present in any
parity or pilot run and is taken from the same harness's A14 runs, analysed and agreed earlier.

    a13_independent.py inputs --manifest PBS_MANIFEST.json --runs $A13/runs --output INPUTS.json

    a13_independent.py --root ROOT --inputs INPUTS.json --output OUT.json [--resamples N] [--batches 5,10,15,20]

INPUTS (published by Qdrant): {"runs": [{"arm": "E1"|"DLI-best"|"HNSW"|"IVF5"|"CLI"|"C-CLI", "path": "$ROOT/.../run",
"batches": "lo:hi", "cpu": ..., "admission": "A13 gates passed"}]}, one entry per admitted window part. An arm's parts
must partition batches 0:21 (half-open; any gap or overlap is rejected); each part contributes only its range. A part's
archive is the run directory's parent, whose SHA256SUMS must list every file read. Per part: the ledger
(run/batches.jsonl: batch, live, live_sha256) must match the plan for every batch in its range, and a part with lo > 0
must have logged `RESUME_OK after_batch=<lo-1>` (searched in the archive's *.log / *.txt). "IVF/5" is accepted as an
alias of IVF5. Updated 8 December 2026 for this format (the 7 December version took "dirs" per arm).

Estimands (frozen). Per (arm, batch): per-query G1 recall = recall30_g1 / k (k = 30, or k_eff if present). W@0.90
under C1: first grid point with 10*S >= 9*n*k (S = summed hits); W interpolates the mean work linearly from the
previous point with fraction (0.9*n*k - S0) / (S1 - S0) clamped at 1; a crossing at the first point is an upper bound
(A2); no crossing = not attained. Latency per batch: the median (mean of the two middle values for even n) of the
timed rows' elapsed_ns at the first grid point reaching 0.90, held fixed within resamples. R(X, Y) = sum_b W_X /
sum_b W_Y (= ratio of batch means) over the estimand batches {5, 10, 15, 20} attained by both (batch 0 descriptive).
Bootstrap: paired, batch-stratified query bootstrap, 10,000 resamples, seed 20261204, a new generator per comparison,
the same query draw for both arms; a resample in which a used batch is not attained by either arm is discarded whole.
95% interval: percentiles 2.5 / 97.5; Bonferroni interval at 0.05 / family size, reported.
Decisions. Family A-100M (size 1): R(DLI-best, E1) on work, "supported" if R <= 0.90 and the upper 95% bound < 1, else
"not supported" (§5.1). Family B-100M (size 4): R(DLI-best, HNSW) and R(DLI-best, IVF5) on work and latency, §5.2:
better (CI < 0.95), worse (CI > 1.05), equivalent (CI inside [0.95, 1.05]), else inconclusive. Family CLI-100M
(size 4): R(CLI, Y) on work for Y in E1, DLI-best, IVF5, HNSW, verdicts as Family B. A2: an upper bound on X only
keeps only "better"/"supported", on Y only keeps only "worse"/"not supported", on both keeps none; otherwise "not
decidable (upper bound)". §5.3: attainment share below 80% of eligible batches gives "descriptive". Exploratory
(interval only, no decision): R(C-CLI, CLI) on work and latency, and R(CLI, Y) on latency for each Y.
Gates re-checked from the rows (§6, A13.6): completeness (every grid point x query, one grid and query set per batch,
timed rows matching work rows in recall), known answer at the exhaustive grid point (mean G1 recall >= 0.999; HNSW via
its exact rows), native equals control for DLI-best (proportional_native work == proportional work, where present),
monotone work in the knob with the A3.3 widening restart for IVF (step n -> min(2n, B), each falling query < 30).

Updated 23 December 2026 for the frozen input list, before any A13 value was computed or a peer output opened:
(1) latency is the plain median, because A13.4 keeps "the primary's definition" (section 4: "the median timed query latency") and A14.5's
order statistic covers A10.2 and A14.2 only; (2) a window without SHA256SUMS uses the post-hoc hashes of PBS_MANIFEST.json (A13 E-14);
(3) A13.16 decides the known answer of E1 and DLI-best, recomputed here from the full-search, control and parity rows; the attribution
at batches 0-15 is the Qdrant side's record; (4) maintenance seconds per batch, descriptive.
"""
import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

import numpy as np

SEED = 20261204
POLICY = {"E1": "mdn_code", "DLI-best": "proportional_native", "HNSW": "hnsw_ef", "IVF5": "static_nprobe",
          "CLI": "cli_budget", "C-CLI": "cli_budget"}
EVALUATED = (0, 5, 10, 15, 20)
ESTIMAND = [5, 10, 15, 20]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


POSTHOC = {}  # job number -> {file: sha256}, from PBS_MANIFEST.json (A13 E-14)


def manifest(archive):
    out = {}
    if not (archive / "SHA256SUMS").exists():
        job = re.search(r"-(\d{8})\.", archive.name)
        if job and job.group(1) in POSTHOC:
            return dict(POSTHOC[job.group(1)])
        raise ValueError("no checksums for " + archive.name)
    for line in (archive / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        out[name.strip().lstrip("*").removeprefix("./")] = digest
    return out


def checked_rows(archive, path, sums):
    name = str(path.relative_to(archive))
    if name not in sums:
        raise ValueError("not checksummed: " + name)
    h = hashlib.sha256()
    out = []
    with path.open("rb") as f:
        for line in f:
            h.update(line)
            out.append(json.loads(line))
    if h.hexdigest() != sums[name]:
        raise ValueError("checksum mismatch: " + name)
    return out


ALIASES = {"IVF/5": "IVF5"}
ADMISSION = "A13 gates passed"
MANIFEST_ADMISSION = "PBS_MANIFEST: COMPLETED (exit 0)"


def inputs_from_manifest(manifest_path, runs_dir):
    """Window parts from Qdrant's a13/PBS_MANIFEST.json (admission, exclusions and replacements) and the run directory
    names `a13-window-<ARM>-w<lo>-<hi>-<job>/run/` (each part covers batches lo <= t < hi). Admitted: a window job whose
    outcome starts with COMPLETED and records exit 0; every other window job is listed under "excluded" with its
    outcome (DELETED, FAILED, replaced by a rerun, not finished). The row gates are re-checked from the rows."""
    m = json.loads(Path(manifest_path).read_text())
    dirs = {}
    for d in sorted(Path(runs_dir).glob("a13-window-*")):
        g = re.fullmatch(r"a13-window-(.+)-w(\d+)-(\d+)-(\d+)(\..*)?", d.name)
        if g:
            dirs[g.group(4)] = (g.group(1), int(g.group(2)), int(g.group(3)), d)
    replaced = {}
    for j in m["jobs"]:
        text = json.dumps(j)
        for old in re.findall(r"RERUN of (\d{8})", j.get("kind", "")) + ([str(j["rerun_of"])[:8]] if j.get("rerun_of") else []):
            replaced[old] = j["job"][:8]
    runs, excluded = [], []
    for j in m["jobs"]:
        job = j["job"][:8]
        if "A13 window" not in j.get("kind", ""):
            continue
        outcome = str(j.get("outcome", ""))
        if job not in dirs:
            excluded.append({"job": job, "reason": "no run directory", "outcome": outcome[:120]})
            continue
        arm, lo, hi, d = dirs[job]
        arm = "IVF5" if arm in ("IVF5", "IVF/5") else arm
        entry = {"arm": arm, "path": "$ROOT/" + str(d.relative_to(Path(runs_dir).parents[1])) + "/run",
                 "batches": f"{lo}:{hi}", "job": job}
        if job in replaced:
            excluded.append({**entry, "reason": "replaced by rerun " + replaced[job], "outcome": outcome[:120]})
        elif outcome.startswith("COMPLETED") and "exit 0" in outcome:
            runs.append({**entry, "admission": MANIFEST_ADMISSION})
        else:
            excluded.append({**entry, "reason": "not admitted", "outcome": outcome[:120] or "no outcome yet"})
    return {"runs": runs, "excluded": excluded}


def span(text):
    lo, hi = (int(x) for x in text.split(":"))
    if not 0 <= lo < hi <= 21:
        raise ValueError("bad batch range " + text)
    return lo, hi


def resume_logged(archive, after):
    """A part that starts after batch 0 must have logged RESUME_OK after_batch=<lo-1> (reopen digest gate, A13.6)."""
    pattern = re.compile(rf"RESUME_OK\b.*\bafter_batch={after}\b")
    for f in sorted(archive.rglob("*.log")) + sorted(archive.rglob("*.txt")):
        try:
            if pattern.search(f.read_text(errors="replace")):
                return str(f.relative_to(archive))
        except OSError:
            continue
    return None


def load_parts(arm, parts, root, plan, batches=EVALUATED):
    """Merge an arm's window parts (A13.6 E-2): their batch ranges must partition 0:21 (no gap, no overlap); each part
    contributes only its range. Per part: admission, checksums, ledger against the plan, RESUME_OK for lo > 0."""
    ranges = sorted((span(p["batches"]), i) for i, p in enumerate(parts))
    expect = 0
    for (lo, hi), _ in ranges:
        if lo != expect:
            raise ValueError(f"{arm}: batch ranges have a {'gap' if lo > expect else 'overlap'} at {min(lo, expect)}")
        expect = hi
    if expect != 21:
        raise ValueError(f"{arm}: batch ranges end at {expect}, not 21")
    policy, panel = POLICY[arm], "test"
    data, source, part_gates = {}, {}, []
    for (lo, hi), i in ranges:
        e = parts[i]
        if e.get("admission") not in (ADMISSION, MANIFEST_ADMISSION):
            raise ValueError(f"{arm}: part {e['path']} not admitted")
        run = Path(e["path"].replace("$ROOT", str(root)))
        archive = run.parent
        sums = manifest(archive)
        if e.get("sha256sums_sha256") and sha256(archive / "SHA256SUMS") != e["sha256sums_sha256"]:
            raise ValueError("SHA256SUMS differs from the input list: " + e["path"])
        g = {"path": e["path"], "batches": e["batches"], "cpu": e.get("cpu"), "ledger": [], "resume": None}
        ledger = {int(r["batch"]): r for r in checked_rows(archive, run / "batches.jsonl", sums)}
        for b in range(lo, hi):
            r, want = ledger.get(b), plan["batches"][b]
            if r is None or r.get("live") != want["live_count"] or r.get("live_sha256") != want["live_sha256"]:
                g["ledger"].append(b)
        if lo > 0:
            g["resume"] = resume_logged(archive, lo - 1)
        g["maintenance_seconds"] = {b: ledger[b]["writes_seconds"] + ledger[b]["maintenance_seconds" if "CLI" in arm else "settle_seconds"]
                                    for b in range(lo, hi) if b in ledger and "writes_seconds" in ledger[b]}
        part_gates.append(g)
        for b in (x for x in batches if lo <= x < hi):
            source[b] = e["path"]
            work = defaultdict(lambda: defaultdict(dict))
            for r in checked_rows(archive, run / f"batch_{b:02d}" / "rows.jsonl", sums):
                if r.get("set", panel) != panel:
                    continue
                cell = work[r["policy"]][int(r["budget"])]
                q = int(r["query"])
                if q in cell:
                    raise ValueError(f"duplicate row: {arm} batch {b} {r['policy']} {r['budget']} {q}")
                cell[q] = r
            timed = defaultdict(dict)
            for r in checked_rows(archive, run / f"batch_{b:02d}" / "timed_rows.jsonl", sums):
                if r.get("set", panel) != panel or r["policy"] != policy:
                    continue
                q = int(r["query"])
                if q in timed[int(r["budget"])]:
                    raise ValueError("duplicate timed row")
                timed[int(r["budget"])][q] = r
            data[b] = {"work": work, "timed": timed}
    return data, source, policy, part_gates


def observe(arm, data, policy):
    """Per batch: matrices and W@0.90; plus the gate findings."""
    out, gates = {}, {"completeness": [], "known_answer": [], "native_control": [], "monotone": [],
                      "timed_equals_work": [], "widening_restarts": []}
    for b, d in sorted(data.items()):
        grid = d["work"].get(policy)
        if not grid:
            gates["completeness"].append([b, "no rows for policy " + policy])
            out[b] = None
            continue
        knobs = sorted(grid)
        ids = sorted(grid[knobs[0]])
        if any(sorted(grid[k]) != ids for k in knobs):
            gates["completeness"].append([b, "unpaired query grid"])
            out[b] = None
            continue
        ks = {int(grid[k][q].get("k_eff", 30)) for k in knobs for q in ids}
        if len(ks) != 1:
            raise ValueError("k varies within a batch")
        k = ks.pop()
        hits = np.array([[int(grid[kn][q]["recall30_g1"]) for q in ids] for kn in knobs], dtype=np.int64)
        work = np.array([[float(grid[kn][q]["scored_total"]) for q in ids] for kn in knobs], dtype=np.float64)
        n = len(ids)
        # Known answer (§6.4): the exhaustive grid point, or HNSW's exact rows.
        if arm == "HNSW":
            exact = d["work"].get("hnsw_exact")
            if not exact:
                gates["known_answer"].append([b, "no hnsw_exact rows"])
            else:
                ex = [int(r["recall30_g1"]) for rows in exact.values() for r in rows.values()]
                if len(ex) != n or 1000 * sum(ex) < 999 * n * k:
                    gates["known_answer"].append([b, "exact search below 0.999", sum(ex) / (len(ex) * k)])
        elif 1000 * int(hits[-1].sum()) < 999 * n * k:
            gates["known_answer"].append([b, knobs[-1], int(hits[-1].sum()) / (n * k)])
        # Native equals control (§6.5), where the control rows exist.
        if arm == "DLI-best" and "proportional" in d["work"]:
            ctrl = d["work"]["proportional"]
            for kn in knobs:
                for q in ids:
                    if int(ctrl[kn][q]["scored_total"]) != int(grid[kn][q]["scored_total"]):
                        gates["native_control"].append([b, kn, q])
        # Monotone work (§6.6, A3.3).
        means = work.mean(axis=1)
        for i in range(len(knobs) - 1):
            if means[i + 1] >= means[i]:
                continue
            falling = work[i] - work[i + 1]
            restart = (arm == "IVF5" and knobs[i + 1] == min(2 * knobs[i], knobs[-1])
                       and bool(np.all(falling[falling > 0] < 30)))
            (gates["widening_restarts"] if restart else gates["monotone"]).append([b, knobs[i], knobs[i + 1]])
        W, idx, upper = w090(hits.sum(axis=1), means, n, k)
        # Timed rows match the work rows (A13.6 "timed = work rows"). A13 E-9 (author, 2026-12-11): CLI and C-CLI time
        # only the W@0.90 grid point (the first budget meeting C1 on the same batch's work pass); the gate and the
        # latency then use that point only. A part that timed every budget (C-CLI window 1, 26446623) is read at the
        # same point.
        timed = d["timed"]
        timed_knobs = knobs if policy != "cli_budget" else ([knobs[idx]] if idx is not None else [])
        if timed:
            for kn in timed_knobs:
                if sorted(timed.get(kn, {})) != ids:
                    gates["timed_equals_work"].append([b, kn, "query set"])
                    break
                if any(int(timed[kn][q]["recall30_g1"]) != int(grid[kn][q]["recall30_g1"]) for q in ids):
                    gates["timed_equals_work"].append([b, kn, "recall"])
            lat = np.array([[float(timed[kn][q]["elapsed_ns"]) if q in timed.get(kn, {}) else np.nan for q in ids]
                            for kn in knobs])
        else:
            gates["timed_equals_work"].append([b, "no timed rows"])
            lat = None
        L = float(np.median(lat[idx])) if (lat is not None and idx is not None) else None
        out[b] = {"ids": ids, "k": k, "knobs": knobs, "hits": hits, "work": work, "lat": lat, "W": W, "idx": idx,
                  "upper": upper, "L": L}
    passed = not any(gates[g] for g in ("completeness", "known_answer", "native_control", "monotone",
                                        "timed_equals_work"))
    return out, {"pass": passed, **{g: v[:50] for g, v in gates.items()},
                 "counts": {g: len(v) for g, v in gates.items()}}


def w090(hits_sum, work_mean, n, k):
    """C1 crossing on summed integer hits: (W, index, upper_bound) or (None, None, False)."""
    target = 9 * n * k
    for i in range(len(hits_sum)):
        if 10 * int(hits_sum[i]) >= target:
            if i == 0:
                return float(work_mean[0]), 0, True
            s0, s1 = int(hits_sum[i - 1]), int(hits_sum[i])
            t = min(1.0, (0.9 * n * k - s0) / (s1 - s0))
            return float(work_mean[i - 1] + t * (work_mean[i] - work_mean[i - 1])), i, False
    return None, None, False


def no_time(r):
    return {k: v for k, v in r.items() if k != "elapsed_ns"}


def attribution_passes(path):
    d = json.loads(path.read_text())
    return {arm: all(d[f"{arm}-{b}"]["pass"] and d[f"{arm}-{b}"]["unexplained"] == [0] for b in EVALUATED) for arm in ("E1", "DLI-best")}


def known_answer_a13_16(arm, spec, root, windows, plan, attribution):
    """A13.16 for E1 and DLI-best, from the rows. windows: {batch: run directory}. Returns {check: bool}."""
    at = lambda key: Path(spec[key].replace("$ROOT", str(root)))
    policy, live = POLICY[arm], plan["batches"][20]["live_count"]
    full, sums = at("full"), manifest(at("full"))
    rows = [r for r in checked_rows(full, full / "full/rows.jsonl", sums) if r["policy"] == policy and r["set"] == "test"]
    top = [r for r in rows if r["budget"] >= 2 * live]
    window = windows[20]
    last = {r["query"]: no_time(r) for r in checked_rows(window.parent, window / "batch_20/rows.jsonl", manifest(window.parent))
            if r["policy"] == policy and r["set"] == "test" and r["budget"] == 2000000}
    levels = lambda p: sorted((m["level"], m["live"], m["buckets"], m["bucket_sizes"]) for m in json.loads(p.read_text())["members"])
    out = {"full search scored every live point": len({r["query"] for r in top}) == len(top) == 1000 and all(r["scored_total"] == live for r in top),
           "known answer at full search": 1000 * sum(r["recall30_g1"] for r in top) >= 999 * 30 * 1000,
           "topology equals the window's": levels(full / "full/topology.json") == levels(window / "batch_20/topology.json"),
           "window rows at budget 2,000,000 reproduced": len(last) == 1000 and last == {r["query"]: no_time(r) for r in rows
                                                                                          if r["budget"] == 2000000}}
    if arm == "DLI-best":
        ctrl = checked_rows(full, full / "control/rows.jsonl", sums)
        side = lambda name: {(r["budget"], r["query"]): r["scored_total"] for r in ctrl if r["policy"] == name and r["set"] == "test"}
        native, offline = side(policy), side("proportional")
        out["native equals control at batch 20"] = len(native) == 18000 and native == offline
    parity, psums = at("parity"), manifest(at("parity"))
    ledger = {r["batch"]: r["live"] for r in checked_rows(parity, parity / "run/batches.jsonl", psums)}
    small = [(b, r) for b in (5, 10) for r in checked_rows(parity, parity / f"run/batch_{b:02d}/rows.jsonl", psums)
             if r["policy"] == policy and r["set"] == "test" and r["budget"] == 2000000]
    out["1M parity run is exhaustive with recall 1"] = len(small) == 2000 and all(
        r["scored_total"] == ledger[b] and r["recall30_g1"] == 30 for b, r in small)
    accept = at("accept")
    record = json.loads(accept.read_text())
    out["acceptance record: only the known answer fails"] = (
        sha256(accept) == spec["accept_sha256"] and all(record["arm_checks"].values()) and len(record["windows"]) == 4
        and all(all(w["checks"].values()) and all(v for k, v in w["gates"].items() if isinstance(v, bool) and k not in ("known_answer", "pass"))
                for w in record["windows"]))
    out["attribution passes at every evaluated batch (Qdrant record)"] = attribution
    return out


def decide(rule, ci):
    if rule == "A":
        return "supported" if ci["point"] <= 0.90 and ci["ci95"][1] < 1 else "not supported"
    lo, hi = ci["ci95"]
    return ("better" if hi < 0.95 else "worse" if lo > 1.05 else
            "equivalent" if lo >= 0.95 and hi <= 1.05 else "inconclusive")


def bound_rule(decision, ux, uy):
    if ux and uy:
        return "not decidable (upper bound)"
    if ux and decision not in ("better", "supported"):
        return "not decidable (upper bound)"
    if uy and decision not in ("worse", "not supported"):
        return "not decidable (upper bound)"
    return decision


def compare(x, y, metric, resamples, family_size, rule, batches=ESTIMAND):
    eligible = [b for b in batches if x.get(b) is not None and y.get(b) is not None]
    used = [b for b in eligible if x[b]["W"] is not None and y[b]["W"] is not None]
    if not used:
        return {"R": None, "decision": "not attained", "attained": 0, "eligible": len(eligible)}
    for b in used:
        if x[b]["ids"] != y[b]["ids"]:
            raise ValueError("query pairing differs between arms")
        if metric == "latency" and (x[b]["L"] is None or y[b]["L"] is None):
            raise ValueError("latency missing at an attained batch")
    key = "W" if metric == "work" else "L"
    R = sum(x[b][key] for b in used) / sum(y[b][key] for b in used)
    rng = np.random.default_rng(SEED)
    vals, rejected = [], 0
    for _ in range(resamples):
        nx = ny = 0.0
        for b in used:
            n = len(x[b]["ids"])
            z = rng.integers(0, n, n)
            if metric == "work":
                vx = w090(x[b]["hits"][:, z].sum(axis=1), x[b]["work"][:, z].mean(axis=1), n, x[b]["k"])[0]
                vy = w090(y[b]["hits"][:, z].sum(axis=1), y[b]["work"][:, z].mean(axis=1), n, y[b]["k"])[0]
                if vx is None or vy is None:
                    rejected += 1
                    break
            else:  # the latency grid point is held fixed within resamples
                vx = float(np.median(x[b]["lat"][x[b]["idx"]][z]))
                vy = float(np.median(y[b]["lat"][y[b]["idx"]][z]))
            nx += vx
            ny += vy
        else:
            vals.append(nx / ny)
    ci = np.percentile(vals, [2.5, 97.5]).tolist()
    level = 0.05 / family_size
    bon = np.percentile(vals, [100 * level / 2, 100 * (1 - level / 2)]).tolist()
    ux = [b for b in used if x[b]["upper"]]
    uy = [b for b in used if y[b]["upper"]]
    result = {"R": R, "ci95": ci, "ci_bonferroni": bon, "attained": len(used), "eligible": len(eligible),
              "batches": used, "resamples_rejected": rejected, "upper_bound_x": ux, "upper_bound_y": uy,
              "per_batch": {str(b): {"X": x[b][key], "Y": y[b][key]} for b in used}}
    if rule is None:
        result["decision"] = "exploratory (no decision)"
        return result
    before = decide(rule, {"point": R, "ci95": ci})
    decision = bound_rule(before, ux, uy)
    if len(used) / len(eligible) < 0.8:
        decision = "descriptive (attainment below 80%)"
    result.update(decision=decision, decision_before_bound_rule=before)
    return result


COMPARISONS = [  # (family, size, rule, X, Y, metric)
    ("A-100M", 1, "A", "DLI-best", "E1", "work"),
    ("B-100M", 4, "B", "DLI-best", "HNSW", "work"),
    ("B-100M", 4, "B", "DLI-best", "HNSW", "latency"),
    ("B-100M", 4, "B", "DLI-best", "IVF5", "work"),
    ("B-100M", 4, "B", "DLI-best", "IVF5", "latency"),
    ("CLI-100M", 4, "B", "CLI", "E1", "work"),
    ("CLI-100M", 4, "B", "CLI", "DLI-best", "work"),
    ("CLI-100M", 4, "B", "CLI", "IVF5", "work"),
    ("CLI-100M", 4, "B", "CLI", "HNSW", "work"),
    ("exploratory", 1, None, "C-CLI", "CLI", "work"),
    ("exploratory", 1, None, "C-CLI", "CLI", "latency"),
    ("exploratory", 1, None, "CLI", "E1", "latency"),
    ("exploratory", 1, None, "CLI", "DLI-best", "latency"),
    ("exploratory", 1, None, "CLI", "IVF5", "latency"),
    ("exploratory", 1, None, "CLI", "HNSW", "latency"),
]


def analyze(inputs, root, resamples, batches=ESTIMAND, plan=None, attribution=None):
    """inputs["runs"]: one entry per admitted window part {arm, path, batches "lo:hi", cpu, admission}."""
    obs, gates, sources = {}, {}, {}
    groups = defaultdict(list)
    for e in inputs["runs"]:
        groups[ALIASES.get(e["arm"], e["arm"])].append(e)
    for arm, parts in groups.items():
        if arm not in POLICY:
            raise ValueError("unknown arm " + arm)
        data, source, policy, part_gates = load_parts(arm, parts, root, plan, tuple(sorted({0, *batches})))
        obs[arm], gates[arm] = observe(arm, data, policy)
        failures = [g for g in part_gates if g["ledger"] or (g["batches"].split(":")[0] != "0" and not g["resume"])]
        gates[arm]["parts"] = part_gates
        gates[arm]["counts"]["part_ledger_or_resume"] = len(failures)
        gates[arm]["pass"] = gates[arm]["pass"] and not failures
        if arm in inputs.get("a13_16", {}):
            checks = known_answer_a13_16(arm, inputs["a13_16"][arm], root, {b: Path(q.replace("$ROOT", str(root))) for b, q in source.items()},
                                         plan, bool((attribution or {}).get(arm)))
            gates[arm]["a13_16"] = checks
            others = [g for g in ("completeness", "native_control", "monotone", "timed_equals_work", "part_ledger_or_resume") if gates[arm]["counts"][g]]
            gates[arm]["pass"] = all(checks.values()) and not others
        upkeep = {b: v for g in part_gates for b, v in g["maintenance_seconds"].items()}
        gates[arm]["mean_maintenance_seconds_1_20"] = float(np.mean([upkeep[b] for b in range(1, 21)])) if set(range(1, 21)) <= set(upkeep) else None
        sources[arm] = {str(b): s for b, s in sorted(source.items())}
    rows = []
    for family, size, rule, X, Y, metric in COMPARISONS:
        if X not in obs or Y not in obs:
            rows.append({"family": family, "X": X, "Y": Y, "metric": metric, "decision": "not run"})
            continue
        result = compare(obs[X], obs[Y], metric, resamples, size, rule, batches)
        if rule is not None and not (gates[X]["pass"] and gates[Y]["pass"]):
            result["decision_ungated"], result["decision"] = result["decision"], "failed gate"
        rows.append({"family": family, "family_size": size, "X": X, "Y": Y, "metric": metric, **result})
    per_arm = {arm: {str(b): (None if o is None else {"W": o["W"], "upper": o["upper"], "L_ns": o["L"],
                                                      "grid_point": None if o["idx"] is None else o["knobs"][o["idx"]],
                                                      "n": len(o["ids"])})
                     for b, o in sorted(v.items())} for arm, v in obs.items()}
    return {"seed": SEED, "resamples": resamples, "estimand_batches": batches, "gates": gates, "sources": sources,
            "per_arm": per_arm, "comparisons": rows}


def main():
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "inputs":
        ip = argparse.ArgumentParser(description="build the A13 window-part list from Qdrant's PBS_MANIFEST.json")
        ip.add_argument("inputs")
        ip.add_argument("--manifest", type=Path, required=True)
        ip.add_argument("--runs", type=Path, required=True)
        ip.add_argument("--output", type=Path, required=True)
        b = ip.parse_args()
        with b.output.open("x") as f:
            json.dump(inputs_from_manifest(b.manifest, b.runs), f, indent=1)
            f.write("\n")
        return
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--inputs", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--resamples", type=int, default=10000)
    ap.add_argument("--batches", default=",".join(map(str, ESTIMAND)),
                    help="estimand batches (A13: 5,10,15,20; the 1M format check uses 1..20)")
    ap.add_argument("--expect-inputs-sha256", default=None)
    ap.add_argument("--plan", type=Path, required=True, help="the W1-100M plan.json (ledger gate)")
    ap.add_argument("--plan-sha256", required=True)
    ap.add_argument("--manifest", type=Path, help="PBS_MANIFEST.json: post-hoc hashes (E-14)")
    ap.add_argument("--attribution", type=Path, help="a13_attribution.json (A13.16 point 3)")
    a = ap.parse_args()
    if a.manifest:
        for j in json.loads(a.manifest.read_text())["jobs"]:
            if isinstance(j.get("review"), dict) and "sha256_posthoc" in j["review"]:
                POSTHOC[j["job"][:8]] = j["review"]["sha256_posthoc"]
    if a.expect_inputs_sha256 and sha256(a.inputs) != a.expect_inputs_sha256:
        raise ValueError("input list hash differs from the request")
    batches = [int(x) for x in a.batches.split(",")]
    if sha256(a.plan) != a.plan_sha256:
        raise ValueError("plan hash differs")
    out = analyze(json.loads(a.inputs.read_text()), a.root.resolve(), a.resamples, batches,
                  json.loads(a.plan.read_text()), attribution_passes(a.attribution) if a.attribution else None)
    out["inputs_sha256"] = sha256(a.inputs)
    with a.output.open("x") as f:
        json.dump(out, f, indent=1, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
