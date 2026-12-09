"""Compare the independent A14.3 output with Qdrant's A14_3.json (1e-9 relative on every value, identical labels).

    python3 compare_a14_3.py OURS.json THEIRS.json
"""
import json
import sys

TOL = 1e-9


def rel(a, b):
    return abs(a - b) / max(abs(a), abs(b), 1e-300)


def main():
    ours, theirs = (json.load(open(p)) for p in sys.argv[1:3])
    key = lambda r: (r["X"], r["Y"], r["metric"])  # noqa: E731
    a = {key(r): r for r in ours["comparisons"]}
    b = {key(r): r for r in theirs["comparisons"]}
    out = {"rows": len(a), "rows_peer": len(b), "values": 0, "labels": 0, "max_rel": 0.0, "mismatches": []}
    if set(a) != set(b):
        out["mismatches"].append(["row set", sorted(map(str, set(a) ^ set(b)))])
    for k in sorted(set(a) & set(b)):
        x, y = a[k], b[k]
        nums = [("R", x.get("R"), y.get("R"))]
        for f in ("ci95", "ci_bonferroni"):
            for i in (0, 1):
                nums.append((f"{f}[{i}]", (x.get(f) or [None, None])[i], (y.get(f) or [None, None])[i]))
        for bt in sorted(set(x.get("per_batch", {})) | set(y.get("per_batch", {})), key=int):
            px, py = x.get("per_batch", {}).get(bt), y.get("per_batch", {}).get(bt)
            if px is None or py is None:
                out["mismatches"].append([str(k), f"batch {bt} present on one side"])
                continue
            for s in ("X", "Y"):
                nums.append((f"per_batch[{bt}].{s}", px[s], py[s]))
                out["labels"] += 1
                if px.get(s + "_kind") != py.get(s + "_kind"):
                    out["mismatches"].append([str(k), f"batch {bt} {s}_kind", px.get(s + "_kind"), py.get(s + "_kind")])
        for name, u, v in nums:
            if u is None and v is None:
                continue
            out["values"] += 1
            if u is None or v is None:
                out["mismatches"].append([str(k), name, u, v])
                continue
            r = rel(u, v)
            out["max_rel"] = max(out["max_rel"], r)
            if r > TOL:
                out["mismatches"].append([str(k), name, u, v, r])
        for f in ("decision", "batches", "attained_both"):
            out["labels"] += 1
            if x.get(f) != y.get(f):
                out["mismatches"].append([str(k), f, x.get(f), y.get(f)])
    out["agree"] = not out["mismatches"]
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
