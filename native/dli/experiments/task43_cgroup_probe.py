"""M-PG prerequisite: does the PBS job's cgroup enforce the cap, with page cache charged? (host Python, stdlib only)

    task43_cgroup_probe.py --requested-bytes N --scratch DIR --output OUT.json

Engineering evidence only; no research data are read. Steps:
1. Find this process's memory cgroup (v1 or v2) and record its limit, memory+swap/swap limit and counters
   (task43_memory_snapshot.snapshot). The limit must equal the PBS request (require_cap).
2. Page cache is charged: write a file of 1.5x the cap to node-local scratch, drop it from the page cache
   (posix_fadvise DONTNEED), then read it back; the charged file cache must rise above zero while charged memory
   stays at or below the limit (reclaim inside the cgroup, not unlimited host cache).
3. Enforcement: a child process allocates and touches anonymous memory in 64 MiB steps up to 1.5x the cap. It must be
   killed (SIGKILL by the OOM killer) before it reaches the cap plus 64 MiB; it must never finish.
The job passes only if all three hold. Nothing here sets a research cap or measures B or F.
"""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from task43_memory_snapshot import require_cap, snapshot  # noqa: E402

MIB = 1 << 20
STEP = 64 * MIB


def memory_cgroup(proc_self=Path("/proc/self/cgroup"), root=Path("/sys/fs/cgroup")):
    lines = proc_self.read_text().splitlines()
    for line in lines:  # v2 unified: "0::/path"
        hid, controllers, path = line.split(":", 2)
        if hid == "0" and controllers == "" and (root / path.lstrip("/") / "memory.current").exists():
            return root / path.lstrip("/")
    for line in lines:  # v1: "N:memory:/path"
        hid, controllers, path = line.split(":", 2)
        if "memory" in controllers.split(","):
            for base in (root / "memory", root / "memory,cpuacct"):
                d = base / path.lstrip("/")
                if (d / "memory.usage_in_bytes").exists():
                    return d
    raise RuntimeError("memory cgroup of this process not found")


def walk_up_to_limit(directory, requested):
    """The job's limit may sit on an ancestor (PBS job cgroup); return the nearest directory carrying it."""
    d = directory
    while True:
        obs = snapshot(d)
        if obs["memory_limit_bytes"] == requested:
            return d, obs
        if d.parent == d or not (d.parent / ("memory.current" if obs["version"] == 2 else "memory.usage_in_bytes")).exists():
            return directory, snapshot(directory)
        d = d.parent


HOG = r"""
import mmap, sys
step, limit = int(sys.argv[1]), int(sys.argv[2])
blocks, total = [], 0
while total < limit:
    m = mmap.mmap(-1, step)
    for i in range(0, step, 4096):
        m[i] = 1
    blocks.append(m); total += step
    print(total, flush=True)
print("FINISHED", flush=True)
"""


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--requested-bytes", type=int, required=True)
    p.add_argument("--scratch", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    req = a.requested_bytes
    result = {"requested_bytes": req, "checks": {}}
    cg = memory_cgroup()
    cg, obs = walk_up_to_limit(cg, req)
    result["cgroup"] = str(cg)
    result["initial"] = {k: v for k, v in obs.items() if k != "stats"}
    try:
        require_cap(obs, req)
        result["checks"]["limit_matches_request"] = True
    except ValueError as exc:
        result["checks"]["limit_matches_request"] = False
        result["limit_error"] = str(exc)

    # 2. page cache charged and reclaimed under the limit
    path = a.scratch / "cgroup-probe.bin"
    size = (req * 3 // 2) // MIB * MIB
    block = os.urandom(MIB)
    with path.open("xb") as f:
        for _ in range(size // MIB):
            f.write(block)
        f.flush()
        os.fsync(f.fileno())
        os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
    after_drop = snapshot(cg)
    peak_file, peak_charged, samples = 0, 0, []
    with path.open("rb") as f:
        for i in iter(lambda: f.read(8 * MIB), b""):
            o = snapshot(cg)
            peak_file = max(peak_file, o["file_cache_bytes"] or 0)
            peak_charged = max(peak_charged, o["charged_bytes"] or 0)
            if len(samples) < 400:
                samples.append([o["charged_bytes"], o["file_cache_bytes"]])
    path.unlink()
    result["page_cache"] = {"file_bytes": size, "after_drop_file_cache": after_drop["file_cache_bytes"],
                            "peak_file_cache": peak_file, "peak_charged": peak_charged, "samples": samples[::10]}
    result["checks"]["page_cache_charged"] = peak_file > after_drop["file_cache_bytes"] + 256 * MIB
    result["checks"]["charged_within_limit"] = peak_charged <= req

    # Written before the allocation test: if the cgroup kills the whole job (oom.group), steps 1-2 survive.
    a.output.write_text(json.dumps({**result, "pass": None, "stage": "before enforcement"}, indent=2) + "\n")
    # 3. enforcement: an anonymous allocation past the cap is killed
    started = time.monotonic()
    child = subprocess.run([sys.executable, "-I", "-c", HOG, str(STEP), str(req * 3 // 2)],
                           capture_output=True, text=True, timeout=600)
    lines = child.stdout.split()
    reached = max([int(x) for x in lines if x.isdigit()] or [0])
    result["enforcement"] = {"returncode": child.returncode, "reached_bytes": reached,
                             "finished": "FINISHED" in lines, "seconds": round(time.monotonic() - started, 1),
                             "swap_charged_after": snapshot(cg).get("swap_charged_bytes")}
    result["checks"]["oom_kill"] = (child.returncode == -signal.SIGKILL and "FINISHED" not in lines
                                    and reached <= req + STEP)
    final = snapshot(cg)
    result["final"] = {k: v for k, v in final.items() if k != "stats"}
    result["pass"] = all(result["checks"].values())
    a.output.write_text(json.dumps(result, indent=2) + "\n")  # replaces the partial record
    print(json.dumps({"pass": result["pass"], "checks": result["checks"]}))
    sys.exit(0 if result["pass"] else 1)


if __name__ == "__main__":
    main()
