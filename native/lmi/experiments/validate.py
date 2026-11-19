"""Independently reconstruct prototype choices and check saved benchmark plans."""
import ast
import csv
import json
from pathlib import Path
import statistics
import struct


def rows(path):
    with open(path, newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def embeddings(path):
    with open(path, newline="", encoding="ascii") as stream:
        return {int(key): ast.literal_eval(value) for key, value in csv.reader(stream)}


def plan_nodes(node):
    yield node
    for child in node.get("Plans", ()):
        yield from plan_nodes(child)


def ids(text):
    return [int(x) for x in text.strip("{}").split(",") if x]


csv.field_size_limit(2 * 16 * 1024 * 1024 + 2)
with open("model-registry.csv", newline="", encoding="ascii") as stream:
    _, payload = next(csv.reader(stream))
model = bytes.fromhex(payload.removeprefix("\\x"))
magic, dim, hidden, buckets = struct.unpack_from("<4s3I", model)
assert magic == b"LMI1" and hidden == 2 * dim
weights = struct.unpack_from(f"<{(len(model)-16)//4}f", model, 16)
means = [
    weights[hidden * (dim + 1) + i * hidden: hidden * (dim + 1) + i * hidden + dim]
    for i in range(buckets)
]


def bucket_order(v):
    # Signed ReLU is algebraically linear. This independent reconstruction
    # accumulates in Python float64, so agreement is empirical near boundaries.
    logits = [sum(x*y for x, y in zip(mean, v)) for mean in means]
    return sorted(range(buckets), key=lambda b: (-logits[b], b))


assignments = {key: bucket_order(v)[0] for key, v in embeddings("corpus.csv").items()}
orders = {key: bucket_order(v) for key, v in embeddings("queries.csv").items() if key > 20}
queries = rows("benchmark-queries.csv")
truth = {int(row["qid"]): ids(row["ids"]) for row in queries if row["method"] == "exact"}
plans = rows("benchmark-plans.csv")
db_index = {"lmi": "bench_lmi", "ivfflat": "bench_ivf", "hnsw": "bench_hnsw"}
seen = set()
for row in plans:
    key = row["method"], int(row["effort"]), row["mode"]
    assert key not in seen, key
    seen.add(key)
    nodes = list(plan_nodes(json.loads(row["plan"])[0]["Plan"]))
    if row["mode"] == "measured":
        if row["method"] == "exact":
            assert any(n["Node Type"] == "Seq Scan" for n in nodes)
        else:
            assert any(n.get("Index Name") == db_index[row["method"]] for n in nodes)

assert len(queries) == 1000 and len(truth) == 100 and len(plans) == 20
coverage = {}
for row in queries:
    method, effort, qid = row["method"], int(row["effort"]), int(row["qid"])
    found, gold = ids(row["ids"]), truth[qid]
    assert len(found) == len(set(found)) == 30 and all(i in assignments for i in found)
    for k in (10, 30):
        observed = len(set(found[:k]) & set(gold[:k])) / k
        assert abs(observed - float(row[f"recall{k}"])) < 1e-10
    if method != "lmi":
        continue
    selected = set(orders[qid][:effort])
    assert all(assignments[i] in selected for i in found), (effort, qid)
    eligible = [sum(assignments[i] in selected for i in gold[:k]) / k for k in (10, 30)]
    coverage.setdefault(effort, []).append(eligible)
    if effort == buckets:
        assert found == gold

output = {
    "queries_per_configuration": 100,
    "plan_records_checked": len(plans),
    "all_bucket_order_parity": 100,
    "lmi_candidate_membership_checked": sum(len(x) for x in coverage.values()),
    "reconstructed_candidate_coverage": {
        probes: {"at10": statistics.mean(t[0] for t in samples),
                 "at30": statistics.mean(t[1] for t in samples)}
        for probes, samples in coverage.items()
    },
    "candidate_coverage_note": "LMI only, reconstructed float64 assignments, separate from returned recall.",
}
Path("benchmark-validation.json").write_text(json.dumps(output, indent=2) + "\n")
print(json.dumps(output, indent=2))
