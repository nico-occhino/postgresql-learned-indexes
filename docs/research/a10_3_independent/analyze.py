"""Independent Family D estimator from admitted A10.3 server rows.

No Qdrant analysis module is imported. A manifest names only admitted archives;
every consumed row is checked against its archive SHA256SUMS. Work is the
server's already summed per-shard ``scored_total`` counter. Latency is the
client's timed ``elapsed_ns`` at the first full-panel G1 crossing.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

SEED = 20261204
FAMILY_SIZE = 18
K = 30
N = 1000
PANEL = "test"  # the registered panel; a pipeline check on a gate run may set "val" (and N = 64)
GATE_FILE = "gates.json"  # the A10.3 archives' gate record; A14.3 feasibility gates write "gate.json"
RESAMPLES = 10_000
POLICY = {"DLI-best": "server", "HNSW": "server_hnsw"}


def digest(path):
    h = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def checksums(archive):
    out = {}
    for line in (archive / "SHA256SUMS").read_text().splitlines():
        value, name = line.split(maxsplit=1)
        name = name.removeprefix("./")
        if name in out:
            raise ValueError(f"duplicate checksum path {name}")
        out[name] = value
    return out


def checked_jsonl(path, archive, hashes):
    name = str(path.relative_to(archive))
    if name not in hashes or digest(path) != hashes[name]:
        raise ValueError(f"missing or mismatched archive checksum {name}")
    with path.open() as stream:
        for line in stream:
            yield json.loads(line)


def span(text):
    if text in (None, "all"):
        return 0, N
    lo, hi = map(int, text.split(":"))
    if not 0 <= lo < hi <= N:
        raise ValueError("bad query range")
    return lo, hi


def schedule():
    rows = []
    for shards in (2, 4, 8):
        for arm in ("DLI-best", "HNSW"):
            for metric in ("work", "latency"):
                rows.append(((arm, shards), (arm, 1), metric))
        for metric in ("work", "latency"):
            rows.append((("DLI-best", shards), ("HNSW", shards), metric))
    assert len(rows) == FAMILY_SIZE
    return rows


def first_crossing(hits, work):
    """Apply C1 on integer summed G1 hits, then interpolate mean work."""
    n = hits.shape[1]
    sums = hits.astype(np.int64).sum(axis=1)
    means = work.mean(axis=1)
    target = 0.9 * K * n
    for j, total in enumerate(sums):
        if 10 * int(total) < 9 * K * n:
            continue
        if j == 0:
            return float(means[j]), "upper_bound", j
        if sums[j] <= sums[j - 1]:
            raise ValueError("nonincreasing first-crossing bracket")
        fraction = min(1.0, max(0.0, (target - sums[j - 1]) / (sums[j] - sums[j - 1])))
        return float(means[j - 1] + fraction * (means[j] - means[j - 1])), "interpolated", j
    return None, "not_attained", None


def load_arm(entries, root):
    """Merge disjoint query parts before choosing any knob."""
    ranges = [span(e.get("queries")) for e in entries]
    coverage = [q for lo, hi in ranges for q in range(lo, hi)]
    if sorted(coverage) != list(range(N)):
        raise ValueError("query parts do not cover the panel exactly once")
    arm = entries[0]["arm"]
    if arm not in POLICY or any(e["arm"] != arm or e["S"] != entries[0]["S"] for e in entries):
        raise ValueError("mixed arm or shard count")
    data = {}
    for batch in range(1, 21):
        tables = {"work": defaultdict(dict), "timed": defaultdict(dict)}
        for e, (lo, hi) in zip(entries, ranges):
            if e.get("admission") != "A10.3 gates passed":
                raise ValueError("run not admitted")
            run = Path(e["path"].replace("$ROOT", str(root)))
            archive = run.parent
            manifest = checksums(archive)
            gate_path = archive / GATE_FILE
            if digest(gate_path) != manifest.get(GATE_FILE) or not json.loads(gate_path.read_text())["pass"]:
                raise ValueError("archive gate absent or failed")
            for kind, filename in (("work", "rows.jsonl"), ("timed", "timed_rows.jsonl")):
                path = run / f"batch_{batch:02d}" / filename
                for row in checked_jsonl(path, archive, manifest):
                    if row["set"] != PANEL or row["policy"] != POLICY[arm]:
                        continue
                    q, budget = int(row["query"]), int(row["budget"])
                    if not lo <= q < hi or budget <= 0:
                        raise ValueError("row outside assigned query range or search grid")
                    table = tables[kind][budget]
                    if q in table:
                        raise ValueError("duplicate row key")
                    if kind == "work":
                        hits, scored = int(row["recall30_g1"]), int(row["scored_total"])
                        if not 0 <= hits <= K or scored <= 0:
                            raise ValueError("bad G1 or scored-vector count")
                        table[q] = (hits, scored)
                    else:
                        elapsed = int(row["elapsed_ns"])
                        if elapsed < 0:
                            raise ValueError("negative client latency")
                        table[q] = elapsed
        knobs = sorted(tables["work"])
        if not knobs or sorted(tables["timed"]) != knobs:
            raise ValueError("missing or inconsistent timed grid")
        if any(sorted(tables[kind][b]) != list(range(N)) for kind in tables for b in knobs):
            raise ValueError("incomplete full-panel grid")
        hits = np.asarray([[tables["work"][b][q][0] for q in range(N)] for b in knobs], dtype=np.int16)
        work = np.asarray([[tables["work"][b][q][1] for q in range(N)] for b in knobs], dtype=np.float64)
        timed = np.asarray([[tables["timed"][b][q] for q in range(N)] for b in knobs], dtype=np.float64)
        data[batch] = {"knobs": knobs, "hits": hits, "work": work, "timed": timed}
    return data


def classify(point, ci, attained_share, x_upper, y_upper):
    if attained_share < 0.8:
        decision = "descriptive"
    elif ci[1] < 0.95:
        decision = "better"
    elif ci[0] > 1.05:
        decision = "worse"
    elif ci[0] >= 0.95 and ci[1] <= 1.05:
        decision = "equivalent"
    else:
        decision = "inconclusive"
    before = decision
    if decision == "descriptive":
        return decision, before
    if x_upper and y_upper:
        decision = "not decidable (upper bound)"
    elif x_upper and decision not in ("better", "descriptive"):
        decision = "not decidable (upper bound)"
    elif y_upper and decision not in ("worse", "descriptive"):
        decision = "not decidable (upper bound)"
    return decision, before


def compare(left, right, metric, resamples=RESAMPLES):
    if metric not in ("work", "latency"):
        raise ValueError("unknown metric")
    per = {}
    for batch in range(1, 21):
        xw, xkind, xj = first_crossing(left[batch]["hits"], left[batch]["work"])
        yw, ykind, yj = first_crossing(right[batch]["hits"], right[batch]["work"])
        x = xw if metric == "work" or xj is None else float(np.median(left[batch]["timed"][xj]))
        y = yw if metric == "work" or yj is None else float(np.median(right[batch]["timed"][yj]))
        per[batch] = {"X": x, "Y": y, "X_kind": xkind, "Y_kind": ykind,
                      "X_index": xj, "Y_index": yj}
    used = [b for b, p in per.items() if p["X"] is not None and p["Y"] is not None]
    share = len(used) / 20
    public = {str(b): {k: v for k, v in p.items() if not k.endswith("_index")}
              for b, p in per.items()}
    result = {"batches": list(range(1, 21)), "attained_both": len(used),
              "attained_share": share, "per_batch": public,
              "upper_bound_batches": {"A": [b for b in used if per[b]["X_kind"] == "upper_bound"],
                                      "B": [b for b in used if per[b]["Y_kind"] == "upper_bound"]}}
    if not used:
        result.update(R=None, decision="not attained")
        return result
    result["R"] = float(np.mean([per[b]["X"] for b in used]) / np.mean([per[b]["Y"] for b in used]))
    rng = np.random.default_rng(SEED)  # A10.3 estimator: restart for each comparison.
    draws = []
    missed = 0
    for _ in range(resamples):
        xs, ys = [], []
        for b in used:
            pick = rng.integers(0, N, N)
            if metric == "work":
                x, _, _ = first_crossing(left[b]["hits"][:, pick], left[b]["work"][:, pick])
                y, _, _ = first_crossing(right[b]["hits"][:, pick], right[b]["work"][:, pick])
                if x is None or y is None:
                    missed += 1
                    break  # Frozen stream: later batches consume no draw.
            else:
                x = float(np.median(left[b]["timed"][per[b]["X_index"], pick]))
                y = float(np.median(right[b]["timed"][per[b]["Y_index"], pick]))
            xs.append(x)
            ys.append(y)
        if len(xs) == len(used):
            draws.append(float(np.mean(xs) / np.mean(ys)))
    if not draws:
        result.update(decision="not attained", resamples_not_reached=missed)
        return result
    alpha = 0.05 / FAMILY_SIZE
    result["ci95"] = [float(v) for v in np.quantile(draws, [0.025, 0.975])]
    result["ci_bonferroni"] = [float(v) for v in np.quantile(draws, [alpha / 2, 1 - alpha / 2])]
    result["bonferroni_level"] = 1 - alpha
    result["resamples_not_reached"] = missed
    result["decision"], before = classify(result["R"], result["ci95"], share,
        bool(result["upper_bound_batches"]["A"]), bool(result["upper_bound_batches"]["B"]))
    if before != result["decision"]:
        result["decision_before_bound_rule"] = before
    return result


def analyze(manifest, root, resamples=RESAMPLES):
    groups = defaultdict(list)
    for item in manifest["runs"]:
        groups[(item["arm"], int(item["S"]))].append(item)
    arms = {key: load_arm(parts, root) for key, parts in groups.items()}
    rows = []
    for xkey, ykey, metric in schedule():
        row = {"X": f"{xkey[0]} S={xkey[1]}", "Y": f"{ykey[0]} S={ykey[1]}",
               "metric": metric, "family": "D", "family_size": FAMILY_SIZE}
        if xkey not in arms or ykey not in arms:
            row.update(R=None, decision="not run")
        else:
            row.update(compare(arms[xkey], arms[ykey], metric, resamples))
        rows.append(row)
    return {"estimator": "independent Family D from frozen A10.3 rules", "resamples": resamples,
            "family_size": FAMILY_SIZE, "decisions": dict(Counter(r["decision"] for r in rows)),
            "comparisons": rows}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--inputs", type=Path, required=True)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--resamples", type=int, default=RESAMPLES)
    a = p.parse_args()
    result = analyze(json.loads(a.inputs.read_text()), a.root, a.resamples)
    with a.out.open("x") as output:
        json.dump(result, output, indent=2)
        output.write("\n")
    print(json.dumps(result["decisions"]), flush=True)


if __name__ == "__main__":
    main()
