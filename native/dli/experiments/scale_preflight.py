"""Bounded memory-controller, file-cache and TCP probes. Uses no database or corpus."""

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


def memory_group(expected, proc=Path("/proc/self")):
    """Resolve the process's memberships through mountinfo, including hybrid hosts."""
    memberships = {}
    for line in (proc / "cgroup").read_text().splitlines():
        hierarchy, controllers, relative = line.split(":", 2)
        if hierarchy == "0" and not controllers:
            memberships[2] = Path(relative)
        elif "memory" in controllers.split(","):
            memberships[1] = Path(relative)

    candidates = []
    for line in (proc / "mountinfo").read_text().splitlines():
        before, after = line.split(" - ", 1)
        filesystem, _, options = after.split()
        version = 2 if filesystem == "cgroup2" else 1
        if version == 1 and (filesystem != "cgroup" or "memory" not in options.split(",")):
            continue
        fields = before.split()
        # mountinfo escapes whitespace and backslashes in mount paths.
        root, mount = (Path(re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), field))
                       for field in fields[3:5])
        relative = memberships.get(version)
        if relative is None or not relative.is_relative_to(root):
            continue
        member = mount / relative.relative_to(root)
        chain = [member, *(p for p in member.parents if p.is_relative_to(mount))]
        limit_file = "memory.max" if version == 2 else "memory.limit_in_bytes"
        limits = []
        unreadable = 0
        for path in chain:
            try:
                value = (path / limit_file).read_text().strip()
            except FileNotFoundError:
                continue
            except PermissionError:
                unreadable += 1
                continue
            if value != "max":
                limits.append((path, int(value)))
        report("memory_controller", {"version": version, "ancestor_limits": [n for _, n in limits],
                                     "unreadable_limits": unreadable})
        if not limits or unreadable:
            continue
        path, effective = min(limits, key=lambda item: item[1])
        if version == 1:
            # This kernel field also includes ancestors outside the visible mount.
            hierarchy_limit = pairs((member / "memory.stat").read_text()).get("hierarchical_memory_limit")
            report("v1_hierarchical_limit", {"bytes": hierarchy_limit})
            if hierarchy_limit != effective:
                continue
        candidates.append((version, path, effective))
    matches = [(version, path) for version, path, effective in candidates if effective == expected]
    if matches:
        return max(matches, key=lambda match: match[0])
    report("memory_memberships", {"versions": sorted(memberships), "expected_bytes": expected})
    raise RuntimeError("requested bytes do not equal an observable effective memory-controller limit")


def pairs(text):
    return {key: int(value) for key, value in (line.split() for line in text.splitlines())}


def optional_text(path):
    try:
        return path.read_text().strip()
    except (FileNotFoundError, PermissionError):
        return None


def snapshot(version, group):
    def read(name):
        return (group / name).read_text().strip()

    def optional(name):
        return optional_text(group / name)

    stat = pairs(read("memory.stat"))
    faults = resource.getrusage(resource.RUSAGE_SELF).ru_majflt
    if version == 1:
        oom = pairs(read("memory.oom_control"))
        peak = optional("memory.max_usage_in_bytes")
        memsw = {}
        for key, suffix in (("limit", "limit_in_bytes"), ("peak", "max_usage_in_bytes"),
                            ("current", "usage_in_bytes"), ("failcnt", "failcnt")):
            value = optional(f"memory.memsw.{suffix}")
            memsw[key] = int(value) if value is not None else None
        process_io = optional_text(Path("/proc/self/io"))
        return {"current": int(read("memory.usage_in_bytes")),
                "peak": int(peak) if peak is not None else None,
                "anon": stat["total_rss"], "file": stat["total_cache"],
                "shmem": stat.get("total_shmem"), "file_mapped": stat["total_mapped_file"],
                "pgmajfault": stat["total_pgmajfault"],
                "events": {"max": int(read("memory.failcnt")),
                           "under_oom": oom.get("under_oom"), "oom_kill": oom.get("oom_kill")},
                "swap_current": stat.get("total_swap"), "pressure": None, "io": None,
                # These have different scopes from cgroup v2 PSI and io.stat.
                "host_pressure": optional_text(Path("/proc/pressure/memory")),
                "process_io": pairs(process_io.replace(":", "")) if process_io is not None else None,
                "memsw": memsw, "process_major_faults": faults}

    indexed = [dict(field.split("=") for field in line.split()[1:])
               for line in (optional("io.stat") or "").splitlines()]
    peak, swap = optional("memory.peak"), optional("memory.swap.current")
    return {"current": int(read("memory.current")),
            "peak": int(peak) if peak is not None else None,
            **{key: stat[key] for key in ("anon", "file", "shmem", "file_mapped", "pgmajfault")},
            "events": pairs(read("memory.events")), "pressure": optional("memory.pressure"),
            "swap_current": int(swap) if swap is not None else None,
            "io": {key: sum(int(row.get(key, 0)) for row in indexed) for key in ("rbytes", "wbytes")}
                   if indexed and all(all(key in row for key in ("rbytes", "wbytes"))
                                      for row in indexed) else None,
            "process_major_faults": faults}


def report(label, item):
    print(json.dumps({"step": label, **item}), flush=True)


def memory(limit, scratch, *, v1_diagnostic=False):
    version, group = memory_group(limit)
    scope = "v1_diagnostic" if v1_diagnostic else "shared_protocol"
    report("selected_controller", {"version": version, "limit_bytes": limit,
                                   "scope": scope, "v2_required_for_protocol": True})
    if v1_diagnostic and version != 1:
        raise RuntimeError("this diagnostic expects the cgroup-v1 memory controller")
    baseline = snapshot(version, group)
    report("baseline", baseline)
    if baseline["peak"] is not None and baseline["peak"] > limit:
        raise RuntimeError("cgroup lifetime peak already exceeds requested limit")
    if baseline["current"] > limit // 4:
        raise RuntimeError("probe requires an otherwise idle allocation")
    if os.statvfs(scratch).f_bavail * os.statvfs(scratch).f_frsize < 2 * limit:
        raise RuntimeError("scratch needs free capacity of twice the memory limit")

    def disk_cache(row):
        # cgroup file also includes shmem, which is not disk page cache.
        return row["file"] - row["shmem"] if row["shmem"] is not None else None

    def cache_growth(before, after):
        first, last = disk_cache(before), disk_cache(after)
        return last - first if first is not None and last is not None else 0

    with tempfile.TemporaryFile(dir=scratch, buffering=0) as handle:
        fd = handle.fileno()
        # Match the peer's 12 GiB / 8 GiB geometry in diagnostic mode.
        size = limit * 3 // 2 if v1_diagnostic else limit * 5 // 4
        for offset in range(0, size, len(BLOCK)):
            handle.write(BLOCK[:min(len(BLOCK), size - offset)])
        os.fsync(fd)
        os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
        cold = snapshot(version, group)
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
                row = snapshot(version, group)
                peak = max(peak, row["current"])
                report("scan", {"bytes_read": total, "elapsed_s": now - start, **row})
                last, next_report = now, total + max(len(BLOCK), limit // 8)
        warm = snapshot(version, group)
        report("after_read", {"bytes_read": total, **warm})
        os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
        evicted = snapshot(version, group)
        deadline = time.monotonic() + 2
        while cache_growth(evicted, warm) < limit // 4 and time.monotonic() < deadline:
            time.sleep(0.1)
            evicted = snapshot(version, group)
        report("after_evict", evicted)

    peak = max(peak, warm["current"], evicted["current"])
    # Both controllers expose limit hits. Keep v1 results diagnostic:
    # its counters do not establish the v2-based experimental contract.
    oom_ok = (all(evicted["events"][key] == baseline["events"][key]
                  for key in ("oom", "oom_kill")) if version == 2 else
              evicted["events"]["under_oom"] == 0 and
              evicted["events"]["oom_kill"] is not None and
              evicted["events"]["oom_kill"] == baseline["events"]["oom_kill"])
    cap_and_cache = (total == size and size > limit and peak <= limit
                   and (evicted["peak"] is None or evicted["peak"] <= limit)
                   and cache_growth(cold, warm) >= limit // 4
                   and warm["swap_current"] is not None
                   and warm["swap_current"] == baseline["swap_current"] == evicted["swap_current"]
                   and oom_ok)
    limit_events = warm["events"]["max"] - cold["events"]["max"]
    enforcement = cap_and_cache and limit_events > 0
    eviction = cache_growth(evicted, warm) >= limit // 4
    pressure = evicted["pressure"] or ""
    counters = evicted["io"] is not None and pressure.startswith("some ") and "\nfull " in pressure
    passed = version == 2 and enforcement and eviction and counters
    diagnostic_passed, memsw_events = False, None
    if version == 1:
        before, after = cold["memsw"]["failcnt"], evicted["memsw"]["failcnt"]
        if before is not None and after is not None:
            memsw_events = after - before
        process_io = evicted["process_io"] or {}
        diagnostic_passed = (cap_and_cache and eviction and memsw_events is not None
                             and evicted["memsw"]["limit"] is not None
                             and bool(evicted["host_pressure"])
                             and {"read_bytes", "write_bytes"} <= process_io.keys())
    report("memory_verdict", {"controller_version": version, "enforcement": enforcement,
                              "cap_and_cache": cap_and_cache, "counters": counters,
                              "eviction": eviction, "memory_limit_events_during_scan": limit_events,
                              "memsw_limit_events_after_cold": memsw_events,
                              "sampled_current_peak": peak, "p0_v2_passed": passed,
                              "v1_diagnostic_passed": diagnostic_passed})
    return diagnostic_passed if v1_diagnostic else passed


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
    mem.add_argument("--v1-diagnostic", action="store_true",
                     help="classify v1 infrastructure without passing the shared protocol")
    net = modes.add_parser("network")
    net.add_argument("self_address")
    net.add_argument("peer_address")
    net.add_argument("port", type=int)
    args = parser.parse_args()
    try:
        passed = (memory(args.limit_bytes, args.scratch, v1_diagnostic=args.v1_diagnostic)
                  if args.mode == "memory" else
                  exchange(args.self_address, args.peer_address, args.port))
    except (OSError, RuntimeError, ValueError, KeyError, StopIteration) as error:
        report("probe_error", {"error": str(error)})
        passed = False
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
