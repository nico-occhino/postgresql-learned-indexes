"""Compare sealed independent and peer Family D JSON, without recomputation."""

import argparse
from hashlib import sha256
import json
from pathlib import Path


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def compare(ours, peer):
    left = ours["comparisons"]
    right = peer["comparisons"]
    key = lambda row: (row["X"], row["Y"], row["metric"])
    a = {key(row): row for row in left}
    b = {key(row): row for row in right}
    errors = []
    max_relative = 0.0
    numeric_checks = 0

    def equal_number(label, x, y):
        nonlocal max_relative, numeric_checks
        if x is None or y is None:
            if x != y:
                errors.append({"field": label, "ours": x, "peer": y})
            return
        difference = abs(x - y)
        relative = difference / max(abs(y), 1e-12)
        max_relative = max(max_relative, relative)
        numeric_checks += 1
        if relative > 1e-9:
            errors.append({"field": label, "ours": x, "peer": y,
                           "relative_difference": relative})

    if len(left) != 18 or len(right) != 18 or len(a) != 18 or len(b) != 18:
        errors.append({"field": "family_size_or_duplicates", "ours": len(left), "peer": len(right)})
    if a.keys() != b.keys():
        errors.append({"field": "key_set", "only_ours": sorted(set(a) - set(b)),
                       "only_peer": sorted(set(b) - set(a))})
    for cell in sorted(a.keys() & b.keys()):
        x, y = a[cell], b[cell]
        label = "/".join(cell)
        # A10.3 agreement registers these fields. The independent output also
        # carries upper_bound_batches; the peer output instead carries status.
        # They are distinct explanatory schema fields, not common estimands.
        for field in ("decision", "batches", "attained_both", "resamples_not_reached"):
            if x.get(field) != y.get(field):
                errors.append({"field": label + "/" + field,
                               "ours": x.get(field), "peer": y.get(field)})
        for field in ("R", "attained_share"):
            equal_number(label + "/" + field, x.get(field), y.get(field))
        for field in ("ci95", "ci_bonferroni"):
            xv, yv = x.get(field), y.get(field)
            if xv is None or yv is None:
                if xv != yv:
                    errors.append({"field": label + "/" + field, "ours": xv, "peer": yv})
            else:
                if len(xv) != 2 or len(yv) != 2:
                    errors.append({"field": label + "/" + field, "ours": xv, "peer": yv})
                else:
                    for i in range(2):
                        equal_number(label + "/" + field + "/" + str(i), xv[i], yv[i])
        ap, bp = x.get("per_batch") or {}, y.get("per_batch") or {}
        if ap.keys() != bp.keys():
            errors.append({"field": label + "/per_batch_keys",
                           "ours": sorted(ap), "peer": sorted(bp)})
        for batch in sorted(ap.keys() & bp.keys(), key=int):
            for field in ("X", "Y"):
                equal_number(label + "/batch_" + batch + "/" + field,
                             ap[batch].get(field), bp[batch].get(field))
            for field in ("X_kind", "Y_kind"):
                if ap[batch].get(field) != bp[batch].get(field):
                    errors.append({"field": label + "/batch_" + batch + "/" + field,
                                   "ours": ap[batch].get(field), "peer": bp[batch].get(field)})
    return {"verdict": "AGREE" if not errors else "DISAGREE",
            "rows_ours": len(left), "rows_peer": len(right),
            "not_run_ours": sum(r.get("decision") == "not run" for r in left),
            "not_run_peer": sum(r.get("decision") == "not run" for r in right),
            "numeric_checks": numeric_checks, "max_relative_difference": max_relative,
            "mismatches": errors}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ours", type=Path)
    parser.add_argument("peer", type=Path)
    parser.add_argument("--ours-sha256", required=True)
    parser.add_argument("--peer-sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if digest(args.ours) != args.ours_sha256 or digest(args.peer) != args.peer_sha256:
        raise ValueError("input hash mismatch")
    result = compare(json.loads(args.ours.read_text()), json.loads(args.peer.read_text()))
    result.update(ours_sha256=args.ours_sha256, peer_sha256=args.peer_sha256)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    if result["verdict"] != "AGREE":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
