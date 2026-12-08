"""Independent A14.3 (Family D-CLI) on top of the independent A10.3 Family D estimator (`a10_3_independent/analyze.py`).

    a14_3_independent.py --inputs a14_3_inputs.json --a10-3 a10_3_inputs.json --root ROOT --policy CLI=<name>
                         --policy C-CLI=<name> --out OUT.json [--resamples N]

Frozen A14.3: for S in {2, 4} and arm in {CLI, C-CLI}: R(arm at S, arm at 1) and R(arm at S, HNSW at S) on work and
latency; family size 16; §5.2 rule with A2; HNSW from A10.3's frozen input list. A latency row against HNSW is a decision
only when every part of both arms ran on the A10.3 CPU model (AMD EPYC 7543); otherwise "descriptive (CPU model
differs)". The estimator (C1 crossing, query-part merging, paired batch bootstrap restarted per comparison, A2) is the
independent A10.3 one, unchanged; only the arms, policies, schedule and family size differ. The CLI row policy names
are given on the command line (the server rows were not yet observable when this was written) and must match rows.
"""
import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "a10_3_independent"))
sys.path.insert(0, str(HERE))
import analyze as D  # noqa: E402  (the independent A10.3 estimator)

FAMILY_SIZE = 16
A10_3_CPU = "AMD EPYC 7543 32-Core Processor"
CPU_DESCRIPTIVE = "descriptive (CPU model differs)"


def schedule():
    rows = []
    for s in (2, 4):
        for arm in ("CLI", "C-CLI"):
            for metric in ("work", "latency"):
                rows.append(((arm, s), (arm, 1), metric))
                rows.append(((arm, s), ("HNSW", s), metric))
    assert len(rows) == FAMILY_SIZE
    return rows


def batch_span(text):
    """A part's evaluated batch range, half-open "lo:hi" (A14.6); absent means every batch."""
    if text in (None, "all"):
        return 0, 21
    lo, hi = map(int, text.split(":"))
    if not 0 <= lo < hi <= 21:
        raise ValueError("bad batch range")
    return lo, hi


def load_cli_arm(entries, root):
    """As D.load_arm, but each part contributes only its batch range (A14.6): per batch, the parts covering it must
    cover the panel's queries exactly once; rows outside a part's batch range are never read."""
    arm = entries[0]["arm"]
    if any(e["arm"] != arm or e["S"] != entries[0]["S"] for e in entries):
        raise ValueError("mixed arm or shard count")
    data = {}
    for batch in range(1, 21):
        covering = [e for e in entries if batch_span(e.get("batches"))[0] <= batch < batch_span(e.get("batches"))[1]]
        if not covering:
            raise ValueError(f"batch {batch} has no part")
        data[batch] = _load_batch(covering, root, batch)
    return data


def _load_batch(entries, root, batch):
    """One batch of D.load_arm's merge, for the parts that cover it (same checks as D.load_arm)."""
    import numpy as np
    from pathlib import Path as _P
    ranges = [D.span(e.get("queries")) for e in entries]
    if sorted(q for lo, hi in ranges for q in range(lo, hi)) != list(range(D.N)):
        raise ValueError(f"batch {batch}: query parts do not cover the panel exactly once")
    arm = entries[0]["arm"]
    tables = {"work": defaultdict(dict), "timed": defaultdict(dict)}
    for e, (lo, hi) in zip(entries, ranges):
        if e.get("admission") not in ("A10.3 gates passed", "A14.3 gates passed"):
            raise ValueError("run not admitted")
        run = _P(e["path"].replace("$ROOT", str(root)))
        archive = run.parent
        manifest = D.checksums(archive)
        gate_path = archive / D.GATE_FILE
        if D.digest(gate_path) != manifest.get(D.GATE_FILE) or not json.loads(gate_path.read_text())["pass"]:
            raise ValueError("archive gate absent or failed")
        for kind, filename in (("work", "rows.jsonl"), ("timed", "timed_rows.jsonl")):
            for row in D.checked_jsonl(run / f"batch_{batch:02d}" / filename, archive, manifest):
                if row["set"] != D.PANEL or row["policy"] != D.POLICY[arm]:
                    continue
                q, budget = int(row["query"]), int(row["budget"])
                if not lo <= q < hi or budget <= 0:
                    raise ValueError("row outside assigned query range or search grid")
                table = tables[kind][budget]
                if q in table:
                    raise ValueError("duplicate row key")
                if kind == "work":
                    hits, scored = int(row["recall30_g1"]), int(row["scored_total"])
                    if not 0 <= hits <= D.K or scored <= 0:
                        raise ValueError("bad G1 or scored-vector count")
                    table[q] = (hits, scored)
                else:
                    if int(row["elapsed_ns"]) < 0:
                        raise ValueError("negative client latency")
                    table[q] = int(row["elapsed_ns"])
    knobs = sorted(tables["work"])
    if not knobs or sorted(tables["timed"]) != knobs:
        raise ValueError("missing or inconsistent timed grid")
    if any(sorted(tables[kind][b]) != list(range(D.N)) for kind in tables for b in knobs):
        raise ValueError("incomplete full-panel grid")
    hits = np.asarray([[tables["work"][b][q][0] for q in range(D.N)] for b in knobs], dtype=np.int16)
    work = np.asarray([[tables["work"][b][q][1] for q in range(D.N)] for b in knobs], dtype=np.float64)
    timed = np.asarray([[tables["timed"][b][q] for q in range(D.N)] for b in knobs], dtype=np.float64)
    return {"knobs": knobs, "hits": hits, "work": work, "timed": timed}


def analyze(cli_inputs, a10_3_inputs, root, policies, resamples):
    D.FAMILY_SIZE = FAMILY_SIZE  # the Bonferroni level of the D-CLI family
    D.POLICY.update(policies)
    groups = defaultdict(list)
    for e in cli_inputs["runs"]:
        if e["arm"] not in ("CLI", "C-CLI"):
            raise ValueError("unexpected arm in the CLI input list")
        groups[(e["arm"], int(e["S"]))].append(e)
    for e in a10_3_inputs["runs"]:
        if e["arm"] == "HNSW":
            groups[("HNSW", int(e["S"]))].append(e)
    arms = {k: (load_cli_arm(v, root) if k[0] in ("CLI", "C-CLI") else D.load_arm(v, root)) for k, v in groups.items()}
    cpus = {k: sorted({e.get("cpu") for e in v}) for k, v in groups.items()}
    rows = []
    for xk, yk, metric in schedule():
        row = {"X": f"{xk[0]} S={xk[1]}", "Y": f"{yk[0]} S={yk[1]}", "metric": metric, "family": "D-CLI",
               "family_size": FAMILY_SIZE}
        if xk not in arms or yk not in arms:
            row.update(R=None, decision="not run")
        else:
            row.update(D.compare(arms[xk], arms[yk], metric, resamples))
            if metric == "latency" and yk[0] == "HNSW" and not (cpus[xk] == cpus[yk] == [A10_3_CPU]):
                row["decision_rule"], row["decision"] = row["decision"], CPU_DESCRIPTIVE
        rows.append(row)
    return {"estimator": "independent A10.3 Family D estimator, D-CLI schedule", "resamples": resamples,
            "family_size": FAMILY_SIZE, "cpus": {f"{a}/S={s}": v for (a, s), v in sorted(cpus.items())},
            "decisions": dict(Counter(r["decision"] for r in rows)), "comparisons": rows}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--inputs", type=Path, required=True)
    p.add_argument("--a10-3", type=Path, required=True)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--policy", action="append", required=True, help="ARM=row policy name, for CLI and C-CLI")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--resamples", type=int, default=D.RESAMPLES)
    a = p.parse_args()
    policies = dict(x.split("=", 1) for x in a.policy)
    if set(policies) != {"CLI", "C-CLI"}:
        raise SystemExit("give --policy CLI=... and --policy C-CLI=...")
    result = analyze(json.loads(a.inputs.read_text()), json.loads(a.a10_3.read_text()), a.root.resolve(), policies,
                     a.resamples)
    with a.out.open("x") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    print(json.dumps(result["decisions"]))


if __name__ == "__main__":
    main()
