"""Status of submitted F-PG windows from PBS and each window's runtime ledger (input to fpg_replan.py).

    python3 -I fpg_wave_status.py A10_DIR SUBMISSIONS.tsv [SUBMISSIONS.tsv ...] > STATUS.json

One record per job: job, wl, arm, set, first, last, q, state, exit, walltime, sums, eval=[[batch, seconds]...]
(evaluated batches only), replay_s.
"""
import glob
import json
import os
import re
import subprocess
import sys


def main():
    a10, tsvs = sys.argv[1], sys.argv[2:]
    rows = []
    for tsv in tsvs:
        for line in open(tsv):
            j, wl, arm, st, first, last, q = line.rstrip("\n").split("\t")
            info = subprocess.run(["qstat", "-x", "-f", j], capture_output=True, text=True).stdout
            state = re.search(r"job_state = (\w)", info)
            ex = re.search(r"Exit_status = (-?\d+)", info)
            wt = re.search(r"resources_used.walltime = ([\d:]+)", info)
            qs = "" if q in ("-", "") else "-q" + q
            d = glob.glob(f"{a10}/fpg-primary-{wl}-{arm}-{st}-b{first}-{last}{qs}-{j}")
            rec = {"job": j.split(".")[0], "wl": wl, "arm": arm, "set": st, "first": int(first), "last": int(last),
                   "q": q, "state": state.group(1) if state else "?", "exit": ex.group(1) if ex else None,
                   "walltime": wt.group(1) if wt else None, "sums": bool(d) and os.path.exists(d[0] + "/SHA256SUMS")}
            path = f"{d[0]}/run/{wl}/runtime.jsonl" if d else None
            if path and os.path.exists(path):
                rt = [json.loads(x) for x in open(path)]
                rec["eval"] = [(r["batch"], round(r["wall_seconds"])) for r in rt if not r.get("replay_only")]
                rec["replay_s"] = round(sum(r["wall_seconds"] for r in rt if r.get("replay_only")))
            rows.append(rec)
    json.dump(rows, sys.stdout, indent=0)


if __name__ == "__main__":
    main()
