"""Submit and verify the frozen metric and page-reuse windows. Every submission leaves a receipt first.

submit STUDY STAGE STAGE_SHA256 OUT ROOT [--replace WINDOW=JOB:REQUEST_H ...] [--approved NOTE] [--dispatch]
verify OUT   records finished jobs. A walltime cut can be replaced. Another failure needs --approved, the commit and
             note with the author's decision.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

NODE = "select=1:ncpus=8:mem=96gb:scratch_ssd=100gb:cpu_vendor=amd:cl_zenon=False:cl_halmir=False:cl_turin=False"


def require(condition, label):
    if not condition:
        raise ValueError(label)


def events(out):
    path = out / "ledger.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def append(out, **event):
    with (out / "ledger.jsonl").open("a") as f:
        f.write(json.dumps(dict(event, time=dt.datetime.now(dt.timezone.utc).isoformat())) + "\n")
        f.flush()
        os.fsync(f.fileno())


def submit(a):
    require(hashlib.sha256((a.stage / "inputs.sha256").read_bytes()).hexdigest() == a.sha256, "stage hash")
    subprocess.run(["sha256sum", "-c", "--quiet", "inputs.sha256"], cwd=a.stage, check=True)
    plan = {w["id"]: w for w in json.loads((a.stage / "windows.json").read_text()) if w["study"] == a.study}
    last = {}
    for e in events(a.out):
        last[e["id"]] = e
    chosen = [(w, w["request_h"], 1, "") for i, w in plan.items() if i not in last]
    if a.replace:
        chosen = []
        for item in a.replace:
            name, value = item.split("=")
            job, hours = value.split(":")
            e = last[name]
            require(e["status"] == "cut" or (e["status"] == "failed" and a.approved), "not a cut or an approved failure")
            require(e["job"].split(".")[0] == job and 1 <= int(hours) <= 22, "wrong job or request")
            chosen.append((plan[name], int(hours), e["attempt"] + 1, job))
    for w, hours, attempt, replaces in chosen:
        if not a.dispatch:
            print(w["id"], hours)
            continue
        log = a.out / "logs" / f"{w['id']}.{attempt}"
        append(a.out, id=w["id"], status="reserved", job="", attempt=attempt, stage=a.sha256, replaces=replaces)
        job = subprocess.check_output(
            ["qsub", "-N", "pg-" + a.study, "-l", NODE, "-l", f"walltime={hours:02}:00:00", "-o", f"{log}.out", "-e", f"{log}.err",
             "-v", f"IN={a.stage},OUT_ROOT={a.out},LMI_ROOT={a.root},WINDOW={w['id']}", "pg_metrics.pbs"],
            cwd=a.stage, text=True).strip()
        require(re.fullmatch(r"\d+\.pbs[\w.-]+", job), "ambiguous receipt")
        append(a.out, id=w["id"], status="submitted", job=job, attempt=attempt, hours=hours, replaces=replaces,
               stage=a.sha256, approved=a.approved)
        print(job, w["id"], hours)


def check(folder, study):
    require(not list(folder.rglob("FAILED.json")), "failure marker")
    subprocess.run(["sha256sum", "-c", "--quiet", "SHA256SUMS"], cwd=folder, check=True)
    require(list(folder.rglob("driver_complete.json")), "incomplete")
    gates = list(folder.rglob("gates.json"))
    require(len(gates) == (1 if study == "a9m" else 2) and all(json.loads(g.read_text())["pass"] for g in gates), "gates")
    require("database system is shut down" in (folder / "server.log").read_text(), "unclean stop")
    for path in folder.rglob("*.jsonl"):
        for line in path.open():  # a storage fault can leave zero bytes that only close reports
            json.loads(line)


def verify(a):
    last = {}
    for e in events(a.out):
        last[e["id"]] = e
    counts = {}
    for name, e in last.items():
        if e["status"] == "submitted":
            text = subprocess.run(["qstat", "-xf", e["job"]], capture_output=True, text=True).stdout
            state = re.search(r"job_state = (\w)", text)
            code = re.search(r"Exit_status = (-?\d+)", text)
            status = {"R": "running", "Q": "queued"}.get(state.group(1) if state else "", "unknown")
            if state and state.group(1) == "F":
                folder = a.out / f"pg-metrics-{name}-{e['job']}"
                failed = folder.exists() and list(folder.rglob("FAILED.json"))
                detail = f"exit={code.group(1) if code else None}"
                status = "cut" if code and code.group(1) == "-29" and not failed else "failed"
                if code and code.group(1) == "0":
                    try:
                        check(folder, name.split("-")[0])
                        status, detail = "passed", hashlib.sha256((folder / "SHA256SUMS").read_bytes()).hexdigest()
                    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
                        status, detail = "failed", repr(error)[:300]
                host = re.search(r"exec_host = ([\w.-]+)", text)
                append(a.out, id=name, status=status, job=e["job"], attempt=e["attempt"], detail=detail,
                       host=host.group(1) if host else None)
                print(status, e["job"], name, detail)
        else:
            status = e["status"]
        key = name.split("-")[0], status
        counts[key] = counts.get(key, 0) + 1
    print({" ".join(k): v for k, v in sorted(counts.items())})


p = argparse.ArgumentParser(description=__doc__)
sub = p.add_subparsers(dest="action", required=True)
s = sub.add_parser("submit")
s.add_argument("study", choices=["a9m", "reuse"])
s.add_argument("stage", type=Path)
s.add_argument("sha256")
s.add_argument("out", type=Path)
s.add_argument("root", type=Path)
s.add_argument("--replace", nargs="*", default=[])
s.add_argument("--approved", default="")
s.add_argument("--dispatch", action="store_true")
v = sub.add_parser("verify")
v.add_argument("out", type=Path)
if __name__ == "__main__":
    args = p.parse_args()
    {"submit": submit, "verify": verify}[args.action](args)
