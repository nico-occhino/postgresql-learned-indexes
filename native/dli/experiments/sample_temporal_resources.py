"""Snapshot Linux job counters and selected PostgreSQL/client processes."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil


CGROUP_FILES = {
    1: ("memory.stat", "memory.usage_in_bytes", "memory.max_usage_in_bytes", "memory.memsw.usage_in_bytes",
        "memory.memsw.max_usage_in_bytes", "memory.failcnt", "memory.memsw.failcnt"),
    2: ("memory.stat", "memory.current", "memory.peak", "memory.events", "memory.swap.current",
        "memory.swap.peak", "memory.pressure"),
}
STATUS = {"VmRSS", "VmHWM", "RssAnon", "RssFile", "RssShmem", "VmSwap"}
VMSTAT = {"pgfault", "pgmajfault", "pswpin", "pswpout", "nr_dirty", "nr_writeback"}


def read(path):
    try:
        return path.read_text().strip()
    except OSError:
        return None


def fields(text, names=None):
    if text is None:
        return None
    result = {}
    for line in text.splitlines():
        match = re.fullmatch(r"([A-Za-z_0-9]+):?\s+(\d+)(?:\s+kB)?", line)
        if match and (names is None or match[1] in names):
            result[match[1]] = int(match[2])
    return result


def cgroup_memory(pid, root=Path("/sys/fs/cgroup")):
    groups = read(Path(f"/proc/{pid}/cgroup"))
    if groups is None:
        return None
    entries = [line.split(":", 2) for line in groups.splitlines()]
    # Prefer the actual memory-controller hierarchy on hybrid mounts.
    for version, directory in (
        (1, next((root / "memory" / path.lstrip("/") for _, scope, path in entries
                  if "memory" in scope.split(",")), None)),
        (2, next((root / path.lstrip("/") for _, scope, path in entries if not scope), None)),
    ):
        if directory is None or not directory.is_dir():
            continue
        values = {}
        for name in CGROUP_FILES[version]:
            value = read(directory / name)
            if value is not None and value.isdecimal():
                value = int(value)
            elif name in {"memory.stat", "memory.events"}:
                value = fields(value)
            values[name] = value
        if any(value is not None for value in values.values()):
            return {"version": version, "counters": values}
    return None


def process_memory(pid):
    proc = Path(f"/proc/{pid}")
    return {"pid": pid, "status_kib": fields(read(proc / "status"), STATUS),
            "smaps_rollup_kib": fields(read(proc / "smaps_rollup")), "io": fields(read(proc / "io"))}


def capture(path, backend_pid, client_pid):
    return {"utc": datetime.now(timezone.utc).isoformat(), "filesystem_free_bytes": shutil.disk_usage(path).free,
            "cgroup": cgroup_memory(backend_pid), "host_vmstat": fields(read(Path("/proc/vmstat")), VMSTAT),
            "postgres_backend": process_memory(backend_pid), "python_client": process_memory(client_pid)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scratch", type=Path)
    parser.add_argument("backend_pid", type=int)
    parser.add_argument("client_pid", type=int)
    args = parser.parse_args()
    if min(args.backend_pid, args.client_pid) <= 0:
        parser.error("process IDs must be positive")
    print(json.dumps(capture(args.scratch, args.backend_pid, args.client_pid), allow_nan=False))


if __name__ == "__main__":
    main()
