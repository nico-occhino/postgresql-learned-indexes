"""D-PG single-cluster rerun check (dated note of 9 December 2026).

    python3 -I dpg_rerun_check.py A10_DIR ORIGINAL_SUBMISSIONS.tsv RERUN_SUBMISSIONS.tsv OUTPUT.json

Each submissions file lists `job  arm  S  queries` (tab-separated). For every (arm, S, queries) part: the rerun's
per-query `scored_total` and `recall30_g1` must equal the original's for every (batch, query, budget) row (work is
deterministic); and per shard, the median of `shard_client_ns - shard_server_ns` (round trip and client overhead, ms).
Also the part's hosts and their clusters (letters before the first digit of the host name). Exit 1 on any work
difference, so the latency is never used before this check passes.
"""
import glob
import json
import re
import statistics
import sys
from pathlib import Path


def part_dir(a10, arm, S, q, job):
    (d,) = glob.glob(f"{a10}/dpg-main-S{S}-{arm}-q{q}-{job}*")
    return Path(d)


def rows(d, arm):
    out = {}
    for line in open(d / arm / "rows.jsonl"):
        r = json.loads(line)
        out[(r["batch"], r["query"], r["budget"])] = r
    return out


def hosts(d):
    names = [line.split()[0] for line in open(d / "hosts.txt") if line.strip()]
    return names, sorted({re.match(r"[a-z]+", h).group(0) for h in names})


def load(tsv):
    parts = {}
    for line in open(tsv):
        job, arm, S, q = line.rstrip("\n").split("\t")[:4]
        parts[(arm, int(S), q)] = job.split(".")[0]
    return parts


def main():
    a10, orig_tsv, rerun_tsv, output = sys.argv[1:5]
    orig, rerun = load(orig_tsv), load(rerun_tsv)
    report, bad = [], 0
    for key in sorted(rerun):
        arm, S, q = key
        dn = part_dir(a10, arm, S, q, rerun[key])
        do = part_dir(a10, arm, S, q, orig[key])
        rn, ro = rows(dn, arm), rows(do, arm)
        diff = [k for k in ro if k not in rn or rn[k]["scored_total"] != ro[k]["scored_total"]
                or rn[k]["recall30_g1"] != ro[k]["recall30_g1"]]
        extra = [k for k in rn if k not in ro]
        rtt = {}
        for i in range(S):
            gaps = [(r["shard_client_ns"][i] - r["shard_server_ns"][i]) / 1e6 for r in rn.values()]
            rtt[str(i)] = round(statistics.median(gaps), 3)
        names, clusters = hosts(dn)
        ok = not diff and not extra
        bad += not ok
        report.append({"arm": arm, "S": S, "queries": q, "original": orig[key], "rerun": rerun[key], "rows": len(rn),
                       "work_equal": ok, "differing_rows": len(diff), "extra_rows": len(extra),
                       "hosts": names, "clusters": clusters, "single_cluster": len(clusters) == 1,
                       "median_client_minus_server_ms": rtt})
    out = {"parts": len(report), "work_equal_all": bad == 0, "single_cluster_all": all(r["single_cluster"] for r in report),
           "report": report}
    with open(output, "x") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    print(json.dumps({k: out[k] for k in ("parts", "work_equal_all", "single_cluster_all")}))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
