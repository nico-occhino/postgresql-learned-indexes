"""D-PG head-node launcher (host Python, standard library only).

    task43_dpg_launch.py --nodefile F --nodes S --job-id ID --in IN --out OUT -- COORDINATOR_COMMAND...

1. Validates the PBS allocation (S distinct hosts, 8 slots each) and resolves each host's address.
2. Writes OUT/hosts.txt (the servers' only allowed peers) and OUT/shards.json (shard i = i-th host in nodefile order).
3. Starts one server per host with pbsdsh (first slot of each host) and waits until every server is ready.
4. Runs the coordinator command, then always writes OUT/STOP, waits for every pbsdsh task, and requires a clean
   stop record from every node before returning. Exit status: the coordinator's, or 1 on any launch/stop failure.
"""
import argparse
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from task43_node_resources import job_ports  # noqa: E402
from task43_pbs_nodes import leader_slots, worker_commands  # noqa: E402

READY_TIMEOUT = 1200
STOP_TIMEOUT = 1800  # an M-PG snapshot archive is written after the stop


def plan_shards(nodefile_text, nodes, job_id, resolve=socket.gethostbyname):
    leaders = leader_slots(nodefile_text, nodes)
    port = job_ports(job_id)["postgres"]
    shards = [{"host": h.split(".", 1)[0], "fqdn": h, "address": resolve(h), "port": port, "rank": r}
              for h, r in leaders]
    if len({s["address"] for s in shards}) != nodes:
        raise ValueError("allocated hosts do not resolve to distinct addresses")
    return shards


def wait_ready(nodes_dir, shards, procs, timeout=READY_TIMEOUT, poll=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        failed = [s["host"] for s in shards if (nodes_dir / (s["host"] + ".failed")).exists()]
        if failed:
            raise RuntimeError(f"node server failed: {failed}")
        if any(p.poll() is not None for p in procs):
            raise RuntimeError("a node task exited before its server was ready")
        if all((nodes_dir / (s["host"] + ".ready")).exists() for s in shards):
            return
        time.sleep(poll)
    raise TimeoutError("node servers not ready in time")


def stopped_hosts(nodes_dir):
    """Hosts with a stop marker, from a fresh directory listing (no cached per-file attributes)."""
    return {name[:-len(".stopped")] for name in os.listdir(nodes_dir) if name.endswith(".stopped")}


def stop_all(out, nodes_dir, shards, procs, timeout=STOP_TIMEOUT, poll=5.0, grace=60.0, settle=2.0):
    """Signal STOP and succeed once every node has recorded a clean stop (amended 9 December 2026).

    The stop markers are polled with fresh directory listings until all are present or the bounded timeout passes,
    then re-read once after a short settle. Success depends on the markers, not on the per-node worker processes:
    a worker that does not exit within `grace` after every marker is present is terminated and recorded (26395824's
    pbsdsh workers did not return although every server had stopped). The outcome, marker times and any late
    marker or hung worker are written to nodes/stop_record.json.
    """
    (out / "STOP").touch()
    start = time.monotonic()
    deadline = start + timeout
    want = {s["host"] for s in shards}
    seen = {}
    while True:
        for host in stopped_hosts(nodes_dir) & want:
            seen.setdefault(host, round(time.monotonic() - start, 1))
        if want <= set(seen) or time.monotonic() >= deadline:
            break
        if all(p.poll() is not None for p in procs) and not want <= set(seen):
            time.sleep(settle)  # every worker exited: allow the storage view one settle, then decide
            for host in stopped_hosts(nodes_dir) & want:
                seen.setdefault(host, round(time.monotonic() - start, 1))
            break
        time.sleep(poll)
    if not want <= set(seen):  # one more read after a short sync before declaring a missing marker
        time.sleep(settle)
        for host in stopped_hosts(nodes_dir) & want:
            seen.setdefault(host, round(time.monotonic() - start, 1))
    ok = want <= set(seen)
    hung = []
    end = time.monotonic() + (grace if ok else max(1.0, deadline - time.monotonic()))
    for i, p in enumerate(procs):
        try:
            p.wait(timeout=max(0.1, end - time.monotonic()))
        except subprocess.TimeoutExpired:
            hung.append(i)
            p.terminate()
    record = {"ok": ok, "stopped_after_seconds": seen, "missing": sorted(want - set(seen)),
              "late": sorted(h for h, t in seen.items() if t > poll * 2), "workers_terminated": hung}
    (nodes_dir / "stop_record.json").write_text(json.dumps(record, indent=1) + "\n")
    return ok


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--nodefile", type=Path, required=True)
    p.add_argument("--nodes", type=int, required=True)
    p.add_argument("--job-id", required=True)
    p.add_argument("--in", dest="inp", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("command", nargs=argparse.REMAINDER)
    a = p.parse_args()
    command = a.command[1:] if a.command[:1] == ["--"] else a.command
    if not command:
        raise SystemExit("coordinator command required")
    out, nodes_dir = a.out.resolve(), a.out.resolve() / "nodes"
    nodes_dir.mkdir()
    text = a.nodefile.read_text()
    shards = plan_shards(text, a.nodes, a.job_id)
    (out / "hosts.txt").write_text("".join(f"{s['host']} {s['address']}\n" for s in shards))
    (out / "shards.json").write_text(json.dumps(shards, indent=2) + "\n")
    node_cmd = ["/bin/bash", str(a.inp.resolve() / "task43_dpg_node.sh"), str(a.inp.resolve()), str(out), a.job_id]
    cmds = worker_commands(text, a.nodes, str(a.inp.resolve() / "task43_pbsdsh_worker.sh"), str(nodes_dir), node_cmd)
    procs, rc = [], 1
    try:
        for cmd in cmds:
            procs.append(subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        wait_ready(nodes_dir, shards, procs)
        print("servers ready:", " ".join(f"{s['host']}={s['address']}:{s['port']}" for s in shards), flush=True)
        rc = subprocess.run(command).returncode
    except Exception as exc:  # launch failure: still stop every server before returning
        print(f"launch failure: {exc!r}", file=sys.stderr, flush=True)
        rc = 1
    finally:
        if not stop_all(out, nodes_dir, shards, procs):
            print("stop failure: not every node recorded a clean server stop", file=sys.stderr, flush=True)
            rc = rc or 1
    sys.exit(rc)


if __name__ == "__main__":
    main()
