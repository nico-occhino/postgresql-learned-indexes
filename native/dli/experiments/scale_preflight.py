"""Bounded cgroup-v2, file-cache and TCP probes. Uses no database or corpus."""

import argparse
import ipaddress
import json
import os
import re
import resource
import socket
import sys
import subprocess
import tempfile
import time
from pathlib import Path

MIB = 1 << 20
BLOCK = b"x" * (4 * MIB)


def memory_group(expected):
    """Match the actual hard limit in the process ancestry, never a sibling."""
    relative = next(line[3:] for line in Path("/proc/self/cgroup").read_text().splitlines()
                    if line.startswith("0::"))
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        before, after = line.split(" - ", 1)
        if after.split()[0] != "cgroup2":
            continue
        fields = before.split()
        # mountinfo escapes whitespace and backslashes in mount paths.
        root, mount = (Path(re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), field))
                       for field in fields[3:5])
        if not Path(relative).is_relative_to(root):
            continue
        member = mount / Path(relative).relative_to(root)
        chain = [member, *(p for p in member.parents if p.is_relative_to(mount))]
        limits = [(path, (path / "memory.max").read_text().strip())
                  for path in chain if (path / "memory.max").is_file()]
        print(json.dumps({"ancestry_memory_max": [value for _, value in limits]}), flush=True)
        finite = [(path, int(value)) for path, value in limits if value != "max"]
        if finite:
            path, effective = min(finite, key=lambda item: item[1])
            if expected == effective:
                return path
    raise RuntimeError("requested bytes do not equal an observable effective cgroup-v2 memory.max")


def snapshot(group):
    def read(name):
        return (group / name).read_text().strip()

    def pairs(name):
        return {key: int(value) for key, value in
                (line.split() for line in read(name).splitlines())}

    stat = pairs("memory.stat")
    try:
        io = read("io.stat")
    except (FileNotFoundError, PermissionError):
        io = ""
    indexed = [dict(field.split("=") for field in line.split()[1:]) for line in io.splitlines()]
    return {"current": int(read("memory.current")),
            "peak": int(read("memory.peak")) if (group / "memory.peak").exists() else None,
            **{key: stat[key] for key in ("anon", "file", "shmem", "file_mapped", "pgmajfault")},
            "events": pairs("memory.events"), "pressure": read("memory.pressure"),
            "swap_current": int(read("memory.swap.current")) if (group / "memory.swap.current").exists() else None,
            "io": {key: sum(int(row.get(key, 0)) for row in indexed) for key in ("rbytes", "wbytes")}
                   if indexed else None,
            "process_major_faults": resource.getrusage(resource.RUSAGE_SELF).ru_majflt}


def report(label, item):
    print(json.dumps({"step": label, **item}), flush=True)


def memory(limit, scratch):
    group = memory_group(limit)
    baseline = snapshot(group)
    report("baseline", baseline)
    if baseline["peak"] is not None and baseline["peak"] > limit:
        raise RuntimeError("cgroup lifetime peak already exceeds requested limit")
    if not baseline["pressure"].startswith("some ") or "\nfull " not in baseline["pressure"]:
        raise RuntimeError("cgroup memory PSI some/full unavailable")
    if baseline["current"] > limit // 4:
        raise RuntimeError("probe requires an otherwise idle allocation")
    if os.statvfs(scratch).f_bavail * os.statvfs(scratch).f_frsize < 2 * limit:
        raise RuntimeError("scratch needs free capacity of twice the memory limit")

    def disk_cache(row):
        # cgroup file also includes shmem, which is not disk page cache.
        return row["file"] - row["shmem"]

    with tempfile.TemporaryFile(dir=scratch, buffering=0) as handle:
        fd = handle.fileno()
        size = limit * 5 // 4
        for offset in range(0, size, len(BLOCK)):
            handle.write(BLOCK[:min(len(BLOCK), size - offset)])
        os.fsync(fd)
        os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
        cold = snapshot(group)
        report("after_write_and_evict", cold)

        # Keep a known private allocation resident, so the scan competes with
        # anonymous memory and demonstrates page-cache reclaim at the limit.
        resident = bytearray(limit // 8)
        for offset in range(0, len(resident), 4096):
            resident[offset] = 1
        handle.seek(0)
        start = time.monotonic()
        last = start
        total = 0
        peak = 0
        next_report = 0
        while block := handle.read(len(BLOCK)):
            total += len(block)
            now = time.monotonic()
            # Sample at least once per second while transferring, with byte
            # checkpoints for fast transfers and evidence of peak charging.
            if now - last >= 1 or total >= next_report:
                row = snapshot(group)
                peak = max(peak, row["current"])
                report("scan", {"bytes_read": total, "elapsed_s": now - start, **row})
                last, next_report = now, total + max(len(BLOCK), limit // 8)
        warm = snapshot(group)
        report("after_read", {"bytes_read": total, **warm})
        os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
        evicted = snapshot(group)
        deadline = time.monotonic() + 2
        while disk_cache(warm) - disk_cache(evicted) < limit // 4 and time.monotonic() < deadline:
            time.sleep(0.1)
            evicted = snapshot(group)
        report("after_evict", evicted)

    peak = max(peak, warm["current"], evicted["current"])
    # memory.events:max shows the kernel applied pressure, increasing file
    # bytes shows charging, and reading more than the limit with no OOM
    # distinguishes cache reclaim from a test that fits wholly in memory.
    enforcement = (total == size and size > limit and peak <= limit
                   and (evicted["peak"] is None or evicted["peak"] <= limit)
                   and disk_cache(warm) - disk_cache(cold) >= limit // 4
                   and warm["events"]["max"] > cold["events"]["max"]
                   and warm["swap_current"] == baseline["swap_current"] == evicted["swap_current"]
                   and all(evicted["events"][key] == baseline["events"][key]
                           for key in ("oom", "oom_kill")))
    eviction = disk_cache(warm) - disk_cache(evicted) >= limit // 4
    counters = evicted["io"] is not None
    report("memory_verdict", {"enforcement": enforcement, "counters": counters,
                              "eviction": eviction, "sampled_current_peak": peak})
    return enforcement and eviction and counters


def interface_bytes(ip):
    matches = [item["ifname"] for item in
               json.loads(subprocess.check_output(["ip", "-j", "address"]))
               if any(addr["local"] == ip or (
                   item["ifname"] == "lo" and ipaddress.ip_address(ip).is_loopback
                   and ipaddress.ip_interface(f'{addr["local"]}/{addr["prefixlen"]}').version == 4
               ) for addr in item.get("addr_info", []))]
    if len(matches) != 1:
        raise RuntimeError("no unique interface for probe address")
    counters = Path("/sys/class/net") / matches[0] / "statistics"
    return {name: int((counters / name).read_text()) for name in ("rx_bytes", "tx_bytes")}


def exchange(self_address, peer_address, port):
    self_ip = socket.gethostbyname(self_address)
    peer_ip = socket.gethostbyname(peer_address)
    ipaddress.IPv4Address(self_ip)
    before = interface_bytes(self_ip)
    payload = b"pg-scale-preflight\n"
    deadline = time.monotonic() + 40
    with socket.socket() as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((self_ip, port))
        listener.listen(1)
        listener.settimeout(10)
        # Both listeners are started before connecting. The bounded retry only
        # covers startup ordering on a newly allocated second node.
        while True:
            try:
                with socket.create_connection((peer_ip, port), timeout=2,
                                              source_address=(self_ip, 0)) as upstream:
                    upstream.sendall(payload)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.25)
        stream, address = listener.accept()
        with stream:
            stream.settimeout(5)
            received = stream.makefile("rb").readline(len(payload) + 1)
        if address[0] != peer_ip or received != payload:
            raise RuntimeError("unexpected preflight peer or data")
    after = interface_bytes(self_ip)
    delta = {key: after[key] - before[key] for key in before}
    report("network_verdict", {"bidirectional": True, "port": port,
                               "interface_bytes_delta": delta})
    return all(value > 0 for value in delta.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    mem = modes.add_parser("memory")
    mem.add_argument("limit_bytes", type=int)
    mem.add_argument("scratch", type=Path)
    net = modes.add_parser("network")
    net.add_argument("self_address")
    net.add_argument("peer_address")
    net.add_argument("port", type=int)
    args = parser.parse_args()
    try:
        passed = (memory(args.limit_bytes, args.scratch) if args.mode == "memory" else
                  exchange(args.self_address, args.peer_address, args.port))
    except (OSError, RuntimeError, ValueError, KeyError, StopIteration) as error:
        report("probe_error", {"error": str(error)})
        passed = False
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
