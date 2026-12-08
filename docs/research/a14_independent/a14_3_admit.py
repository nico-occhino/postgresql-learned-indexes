"""Independent admission of A14.3 (Family D-CLI) CLI and C-CLI runs from pinned plan, ledgers and kept rows.

    a14_3_admit.py --inputs a14_3_inputs.json --inputs-sha256 SHA --root ROOT --plan PLAN --plan-sha256 SHA --out OUT
    a14_3_admit.py --smoke DIR [DIR ...] --root ROOT --plan PLAN --plan-sha256 SHA --out OUT

Written from PREREGISTRATION.md A10.3 / A14.3 and the A10.3 independent admission (`a10_3_independent/admit.py`),
not from the Qdrant gate code. Per run: SHA256SUMS covers every file read; gates.json passes with 21 batches logged;
COMPLETE.json names the job; the 21-batch ledger matches the plan's live counts and digests with no fallback; every
work row is a test row of the run's query range with k_eff = 30 and the arm's policy (`server_cli`), each grid point
holds every query once, with recall in [0, 30] and positive work; the exhaustive grid point (2,000,000) is a known
answer (G1 hits = 30 for every query); timed rows form the same grid. CPU models are read from hardware.txt.
--smoke checks single run directories (no input list, no design check) and computes no family value.
A14.6: input entries may carry "batches": "lo:hi" (half-open); only those batches are read and checked, and per batch
the parts covering it must partition the panel's queries. Runs that hung in persist after passing their gates are
admitted with RECOVERY.json (post-hoc checksums) in place of COMPLETE.json; the kind is recorded.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

POLICY = {"CLI": "server_cli", "C-CLI": "server_cli"}
EXHAUSTIVE = 2_000_000
EXPECTED = {(arm, s): n for arm in ("CLI", "C-CLI") for s, n in ((1, 8), (2, 8), (4, 4))}
RESUMED = {("CLI", 2): 1}  # A14.6: 26394660 resumes 26364119 for batches 17-20


def digest(path):
    h = sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def checksums(archive):
    out = {}
    for line in (archive / "SHA256SUMS").read_text().splitlines():
        value, name = line.split(maxsplit=1)
        out[name.strip().lstrip("*").removeprefix("./")] = value
    return out


def checked(archive, sums, relative):
    if relative not in sums:
        raise ValueError("not checksummed: " + relative)
    path = archive / relative
    if digest(path) != sums[relative]:
        raise ValueError("checksum mismatch: " + relative)
    return path


def jsonl(path):
    with path.open() as f:
        for line in f:
            yield json.loads(line)


def span(value):
    if value in (None, "all"):
        return 0, 1000
    lo, hi = map(int, value.split(":"))
    if not 0 <= lo < hi <= 1000:
        raise ValueError("bad query span")
    return lo, hi


def batch_span(value):
    """Half-open evaluated batch range of a part (A14.6); absent means all 21 batches."""
    if value in (None, "all"):
        return 0, 21
    lo, hi = map(int, value.split(":"))
    if not 0 <= lo < hi <= 21:
        raise ValueError("bad batch span")
    return lo, hi


def cpus(archive):
    text = (archive / "hardware.txt").read_text() if (archive / "hardware.txt").exists() else ""
    return sorted(set(m.strip() for m in re.findall(r"Model name:\s*(.+)", text)))


def validate(entry, root, plan):
    arm = entry["arm"]
    if arm not in POLICY or int(entry["S"]) not in (1, 2, 4):
        raise ValueError("unexpected arm or shard count")
    run = Path(entry["path"].replace("$ROOT", str(root))).resolve()
    if run.name != "run" or not run.is_relative_to(root.resolve()):
        raise ValueError("run path escapes research root")
    archive = run.parent
    sums = checksums(archive)
    b_lo, b_hi = batch_span(entry.get("batches"))
    gate = json.loads(checked(archive, sums, "gates.json").read_text())
    if not gate.get("pass") or gate.get("batches_logged", 0) < b_hi:
        raise ValueError("archive gate failed or does not cover the part's batches")
    # A14.6: a run that passed its gates but hung in persist is admitted with post-hoc checksums (RECOVERY.json).
    if (archive / "COMPLETE.json").exists():
        marker, completion = json.loads((archive / "COMPLETE.json").read_text()), "complete"
        if marker.get("job") != entry["job"] or not marker.get("status", "").startswith("COMPLETED"):
            raise ValueError("completion marker names another job or a failure")
    elif (archive / "RECOVERY.json").exists():
        marker = json.loads((archive / "RECOVERY.json").read_text())
        completion = "recovered: " + str(marker.get("kind"))
    else:
        raise ValueError("no completion or recovery marker")
    if (archive / "FAILED.json").exists() and completion == "complete":
        raise ValueError("complete run has a failure marker")
    ledger = list(jsonl(checked(archive, sums, "run/batches.jsonl")))
    if len(ledger) < b_hi:
        raise ValueError("batch ledger does not reach the part's last batch")
    lo, hi = span(entry.get("queries"))
    wanted = set(range(lo, hi))
    work_rows = timed_rows = known = 0
    for b in range(b_lo, b_hi):
        exp, obs = plan["batches"][b], ledger[b]
        if obs["batch"] != exp["index"] or obs["live"] != exp["live_count"] or obs["live_sha256"] != exp["live_sha256"]:
            raise ValueError(f"batch {b}: plan ledger mismatch")
        if obs.get("fallbacks") != {}:
            raise ValueError(f"batch {b}: unexpected fallback")
        grid, exact = defaultdict(set), set()
        for r in jsonl(checked(archive, sums, f"run/batch_{b:02d}/rows.jsonl")):
            if r.get("set") != "test":
                continue
            q, budget = int(r["query"]), int(r["budget"])
            if not lo <= q < hi or r.get("k_eff") != 30 or r.get("policy") != POLICY[arm] or budget <= 0:
                raise ValueError(f"batch {b}: row outside the run's panel, policy or k")
            if q in grid[budget] or not 0 <= r["recall30_g1"] <= 30 or r["scored_total"] <= 0:
                raise ValueError(f"batch {b}: duplicate or invalid work row")
            grid[budget].add(q)
            work_rows += 1
            if budget == EXHAUSTIVE:
                if r["recall30_g1"] != 30:
                    raise ValueError(f"batch {b}: exhaustive control missed gold (query {q})")
                exact.add(q)
        if exact != wanted or any(seen != wanted for seen in grid.values()):
            raise ValueError(f"batch {b}: missing known answer or work-grid queries")
        known += len(exact)
        timed = defaultdict(set)
        for r in jsonl(checked(archive, sums, f"run/batch_{b:02d}/timed_rows.jsonl")):
            if r.get("set") != "test" or r.get("policy") != POLICY[arm]:
                continue
            q, budget = int(r["query"]), int(r["budget"])
            if not lo <= q < hi or r["elapsed_ns"] < 0 or q in timed[budget]:
                raise ValueError(f"batch {b}: invalid timed row")
            timed[budget].add(q)
            timed_rows += 1
        if timed != grid:
            raise ValueError(f"batch {b}: timed grid differs from work grid")
    return {"job": entry["job"], "arm": arm, "S": int(entry["S"]), "queries": entry.get("queries", "all"),
            "batches": entry.get("batches", "all"), "completion": completion,
            "cpus": cpus(archive),
            "sha256sums_sha256": digest(archive / "SHA256SUMS"), "work_rows": work_rows, "timed_rows": timed_rows,
            "known_answer_rows": known}


def entry_from_dir(d):
    """Smoke mode: build an entry from a run directory named a10-3-<ARM>-S<S>-q<lo>-<hi>-<job>."""
    m = re.match(r"a10-3-(CLI|C-CLI)-S(\d)-q(\d+)-(\d+)-(\d+\.pbs-m1\.metacentrum\.cz)$", d.name)
    if not m:
        raise ValueError("unrecognised run directory " + d.name)
    return {"arm": m.group(1), "S": int(m.group(2)), "queries": f"{m.group(3)}:{m.group(4)}", "job": m.group(5),
            "path": str(d / "run")}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--inputs", type=Path)
    ap.add_argument("--inputs-sha256")
    ap.add_argument("--smoke", type=Path, nargs="+")
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--plan", type=Path, required=True)
    ap.add_argument("--plan-sha256", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    if digest(a.plan) != a.plan_sha256:
        raise ValueError("plan hash mismatch")
    plan = json.loads(a.plan.read_text())
    if a.smoke:
        entries, design = [entry_from_dir(d.resolve()) for d in a.smoke], None
    else:
        if digest(a.inputs) != a.inputs_sha256:
            raise ValueError("input list hash mismatch")
        entries = [e for e in json.loads(a.inputs.read_text())["runs"] if e["arm"] in POLICY]
        groups = defaultdict(list)
        for e in entries:
            groups[(e["arm"], int(e["S"]))].append(e)
        if {k: len(v) for k, v in groups.items()} != {k: n + RESUMED.get(k, 0) for k, n in EXPECTED.items()}:
            raise ValueError("wrong A14.3 design")
        for parts in groups.values():
            for b in range(21):  # per batch, the covering parts' query ranges partition the panel
                cover = [e for e in parts if batch_span(e.get("batches"))[0] <= b < batch_span(e.get("batches"))[1]]
                if sorted(q for e in cover for q in range(*span(e.get("queries")))) != list(range(1000)):
                    raise ValueError(f"batch {b}: query parts do not cover the panel once")
        design = "16 CLI/C-CLI groups as A14.3"
    records = []
    for e in entries:
        try:
            records.append({"pass": True, **validate(e, a.root.resolve(), plan)})
        except ValueError as exc:
            records.append({"pass": False, "job": e["job"], "arm": e["arm"], "S": e["S"], "error": str(exc)})
    out = {"mode": "smoke" if a.smoke else "admission", "design": design, "plan_sha256": a.plan_sha256,
           "pass": all(r["pass"] for r in records), "runs": records}
    with a.out.open("x") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    print(json.dumps({"pass": out["pass"], "runs": len(records), "failed": [r["job"] for r in records if not r["pass"]]}))


if __name__ == "__main__":
    main()
