"""Independent A14.1 (A12 for the CLI arms) from checksummed rows; never reads the peer analysis.

    a14_1_independent.py --root ROOT --a8 primary_A8_cli_manifest.json --a11 a11_inputs.json --output OUT.json

A12.1 (frozen A12 definitions) for CLI and C-CLI from the A8 runs: per batch (1-20; W3 0-19) and panel, grid points in
knob order with mean G1 recall, mean source-gold recall (recall30) and mean scored work over the full 1,000-query panel;
(a) recall at 50K scored by linear interpolation in mean work ("not reachable" / "<= 50K" / exact / interpolated);
(b) G1 and source-gold recall at the W@0.90 grid point (first C1 crossing: 10*hits >= 9*30*n); (d) mean scored there.
A12.2 on the production path (A14.1) for CLI, C-CLI, DLI-best, HNSW on W1/W2 from the A11 runs (query-range parts merged
per batch): SC = mean over batches 1-20 of the median timed latency at the W@0.90 grid point; MC = mean over batches 1-20
of writes + maintenance seconds (CLI arms) or ingest seconds (DLI-best, HNSW), averaged over parts; AC(QF) =
SC + MC/(QF*I), I = 45,000; QF* = (MC_X - MC_Y) / (I*(SC_Y - SC_X)) for every pair.
"""
import argparse
import collections
import hashlib
import json
import math
import statistics
from pathlib import Path

A8_SHA = "5e9b4fbf985c340f93ca1411a418e59084a5ccb11f81d679bda4793e18536baf"
A11_SHA = "b1155861a4a53031f4963466706d2db5d3f6be4f0d7c72cb853d9673f55d07f8"
QF = (0.001, 0.01, 0.1, 1, 10, 100, 1000)
I = 45000
DELETES = {"W1": 0, "W2": 45000}
CLI_ARMS = ("CLI", "C-CLI")
PROD_ARMS = ("CLI", "C-CLI", "DLI-best", "HNSW")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def manifest(archive):
    out = {}
    for line in (archive / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        name = name.strip().removeprefix("./")
        if name in out:
            raise ValueError("duplicate checksum entry " + name)
        out[name] = digest
    return out


def rows(archive, path, sums):
    """Yield JSON rows; the file's SHA-256 must equal its archive entry (checked after the last line)."""
    name = str(path.relative_to(archive))
    if name not in sums:
        raise ValueError("not checksummed: " + name)
    h = hashlib.sha256()
    with path.open("rb") as f:
        for line in f:
            h.update(line)
            yield json.loads(line)
    if h.hexdigest() != sums[name]:
        raise ValueError("checksum mismatch: " + name)


def c1(hits, queries):
    return 10 * hits >= 9 * 30 * queries


def at_50k(points):
    """points: knob order, each {work, g1}; frozen A12.1a."""
    target = 50000.0
    works = [p["work"] for p in points]
    if all(w > target for w in works):
        return {"kind": "not reachable", "recall": None}
    for i, p in enumerate(points):
        if p["work"] == target:
            return {"kind": "exact", "recall": p["g1"]}
        if i and points[i - 1]["work"] < target < p["work"]:
            q = points[i - 1]
            t = (target - q["work"]) / (p["work"] - q["work"])
            return {"kind": "interpolated", "recall": q["g1"] + t * (p["g1"] - q["g1"])}
    if all(w < target for w in works):
        return {"kind": "<= 50K", "recall": points[-1]["g1"], "max_work": points[-1]["work"]}
    raise ValueError("no upward 50K bracket in knob order")


def a12_1(run, root):
    d = Path(run["dir"].replace("$ROOT", str(root)))
    sums = manifest(d)
    W = run["workload"]
    schedule = range(0, 20) if W == "W3" else range(1, 21)
    panels = ("mq", "ids", "ood") if W == "W3" else ("test",)
    if "panel" in run:  # the W3 CLI runs are split by panel: one run per panel
        if run["panel"] not in panels:
            raise ValueError("unknown panel " + run["panel"])
        panels = (run["panel"],)
    acc = collections.defaultdict(lambda: [0, 0, 0, set()])
    for r in rows(d, d / "rows.jsonl", sums):
        if r["batch"] not in schedule or r["set"] not in panels or int(r["budget"]) <= 0:
            continue
        a = acc[(r["batch"], r["set"], int(r["budget"]))]
        q = int(r["query"])
        if q in a[3]:
            raise ValueError("duplicate row")
        a[3].add(q)
        a[0] += int(r["recall30_g1"])
        a[1] += int(r["recall30"])
        a[2] += int(r["scored"])
    cells = []
    for panel in panels:
        recs = []
        for b in schedule:
            pts = []
            for (bb, s, k), (g, src, w, qs) in sorted(acc.items(), key=lambda x: x[0][2]):
                if bb == b and s == panel:
                    if qs != set(range(1000)):
                        raise ValueError(f"incomplete panel {run['arm']} {W} {b} {panel} {k}")
                    pts.append({"budget": k, "hits": g, "g1": g / 30000, "source": src / 30000, "work": w / 1000})
            if not pts:
                raise ValueError(f"missing batch {b} {panel}")
            cross = next((p for p in pts if c1(p["hits"], 1000)), None)
            recs.append({"batch": b, "at50": at_50k(pts), "crossing": cross})
        r50 = [x["at50"]["recall"] for x in recs if x["at50"]["recall"] is not None]
        cr = [x["crossing"] for x in recs if x["crossing"] is not None]
        cells.append({"workload": W, "seed": run["seed"], "arm": run["arm"], "panel": panel, "batches": len(recs),
                      "r50_mean": sum(r50) / len(r50) if r50 else None, "r50_min": min(r50) if r50 else None,
                      "r50_max": max(r50) if r50 else None,
                      "r50_kinds": dict(collections.Counter(x["at50"]["kind"] for x in recs)),
                      "crossing_batches": len(cr),
                      "g1_at_w090": sum(p["g1"] for p in cr) / len(cr) if cr else None,
                      "source_at_w090": sum(p["source"] for p in cr) / len(cr) if cr else None,
                      "scored_at_w090": sum(p["work"] for p in cr) / len(cr) if cr else None,
                      "per_batch": [{"batch": x["batch"], "r50": x["at50"],
                                     "budget": x["crossing"]["budget"] if x["crossing"] else None} for x in recs]})
    return cells


def a12_2(parts, root):
    """One (workload, arm): SC and MC from its A11 query-range parts."""
    covered, mcs, work, timed = [], [], collections.defaultdict(lambda: [0, set()]), collections.defaultdict(dict)
    for p in parts:
        d = Path(p["path"].replace("$ROOT", str(root)))
        archive = d.parent
        sums = manifest(archive)
        lo, hi = (int(x) for x in p.get("queries", "0:1000").split(":"))  # no range: the whole panel
        covered.extend(range(lo, hi))
        upkeep = []
        for r in rows(archive, d / "batches.jsonl", sums):
            if 1 <= r["batch"] <= 20:
                upkeep.append(r["writes_seconds"] + r["maintenance_seconds"] if p["arm"] in CLI_ARMS
                              else r["ingest_seconds"])
        if len(upkeep) != 20:
            raise ValueError("maintenance batches missing")
        mcs.append(sum(upkeep) / 20)
        for b in range(1, 21):
            for r in rows(archive, d / f"batch_{b:02d}" / "rows.jsonl", sums):
                if r["set"] != "test" or int(r["budget"]) <= 0:
                    continue
                q = int(r["query"])
                if not lo <= q < hi:
                    raise ValueError("row outside the part's query range")
                a = work[(b, int(r["budget"]))]
                if q in a[1]:
                    raise ValueError("duplicate work row")
                a[1].add(q)
                a[0] += int(r["recall30_g1"])
            for r in rows(archive, d / f"batch_{b:02d}" / "timed_rows.jsonl", sums):
                if r["set"] == "test" and int(r["budget"]) > 0:
                    t = timed[(b, int(r["budget"]))]
                    if int(r["query"]) in t:
                        raise ValueError("duplicate timed row")
                    t[int(r["query"])] = int(r["elapsed_ns"])
    if sorted(covered) != list(range(1000)):
        raise ValueError("query ranges do not cover the panel exactly once")
    medians, budgets = [], []
    for b in range(1, 21):
        grid = sorted(k for (bb, k) in work if bb == b)
        point = None
        for k in grid:
            hits, qs = work[(b, k)]
            if qs != set(range(1000)):
                raise ValueError("incomplete merged panel")
            if c1(hits, 1000):
                point = k
                break
        if point is None:
            raise ValueError(f"0.90 not attained at batch {b}")
        t = timed[(b, point)]
        if set(t) != set(range(1000)):
            raise ValueError("incomplete timed panel")
        medians.append(statistics.median(t.values()) / 1e9)
        budgets.append(point)
    return {"SC": sum(medians) / 20, "MC": sum(mcs) / len(mcs), "parts": len(parts), "budgets": budgets,
            "MC_parts": mcs}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--a8", type=Path, required=True)
    ap.add_argument("--a11", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    a = ap.parse_args()
    if sha256(a.a8) != A8_SHA or sha256(a.a11) != A11_SHA:
        raise ValueError("input manifest hash differs from the request")
    root = a.root.resolve()
    a8 = [r for r in json.loads(a.a8.read_text())["runs"] if r["arm"] in CLI_ARMS]
    cells = []
    for i, run in enumerate(a8, 1):
        cells.extend(a12_1(run, root))
        print("A12.1", i, len(a8), run["workload"], run["seed"], run["arm"], flush=True)
    groups = collections.defaultdict(list)
    for p in json.loads(a.a11.read_text())["runs"]:
        if p["arm"] in PROD_ARMS and p["workload"] in DELETES:
            if p.get("admission") != "A11 gates passed":
                raise ValueError("unadmitted A11 part")
            groups[(p["workload"], p["arm"])].append(p)
    prod = {}
    for (W, arm), parts in sorted(groups.items()):
        c = a12_2(parts, root)
        c["AC"] = {str(q): c["SC"] + c["MC"] / (q * I) for q in QF}
        c["QPS"], c["IPS"] = 1 / c["SC"], I / c["MC"]
        c["DPS"] = DELETES[W] / c["MC"] if DELETES[W] else None
        prod[f"{W}/{arm}"] = c
        print("A12.2", W, arm, flush=True)
    pairs = []
    for W in ("W1", "W2"):
        for i, x in enumerate(PROD_ARMS):
            for y in PROD_ARMS[i + 1:]:
                X, Y = prod[f"{W}/{x}"], prod[f"{W}/{y}"]
                dmc, dsc = X["MC"] - Y["MC"], Y["SC"] - X["SC"]
                value = dmc / (I * dsc) if dsc else None
                if value is not None and value > 0 and math.isfinite(value):
                    reading = f"{x} cheaper above QF*" if dsc > 0 else f"{x} cheaper below QF*"
                else:
                    value = None
                    reading = f"{x} always cheaper" if dmc <= 0 and dsc >= 0 else f"{x} never cheaper"
                pairs.append({"workload": W, "X": x, "Y": y, "qf_star": value, "reading": reading})
    out = {"a8_sha256": A8_SHA, "a11_sha256": A11_SHA, "a12_1": cells, "a12_2": prod, "break_even": pairs}
    with a.output.open("x") as f:
        json.dump(out, f, indent=1, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
