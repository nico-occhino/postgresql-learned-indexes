"""WAL_CHECK end of run: the standby must have replayed everything, without a consistency failure, to the same pages.

Called by run_wsl.sh with WAL_CHECK=1 after every suite has run on the primary while a streaming standby replayed
with wal_consistency_checking = 'all'. Steps:
1. Wait until the standby has replayed the primary's current WAL position.
2. Fail if the standby log reports an inconsistent page or a PANIC (wal_consistency_checking stops replay there).
3. List every index of the dli, cli, lmi, ivfflat and hnsw access methods in every database of the primary.
4. Stop the primary (fast; its shutdown checkpoint streams to the standby), wait for the standby to replay it,
   restartpoint and stop the standby, then compare each index's files page by page. Only the free-space hole between
   pd_lower and pd_upper is masked (WAL does not carry it); every other byte, including page LSNs, must be equal.
Exit 1 on any failure; prints one PASS line otherwise.
"""
import argparse
import re
import struct
import subprocess
import sys
import time
from pathlib import Path

AMS = ("dli", "cli", "lmi", "ivfflat", "hnsw")
PAGE = 8192


PORTS = {}


def psql(bin_dir, socket, db, sql):
    port = ["-p", PORTS[socket]] if socket in PORTS else []
    out = subprocess.run([f"{bin_dir}/psql", "-X", "-h", socket, *port, "-d", db, "-Atqc", sql],
                         capture_output=True, text=True, check=True)
    return out.stdout.strip()


def lsn(text):
    hi, lo = text.split("/")
    return (int(hi, 16) << 32) | int(lo, 16)


def wait_replay(bin_dir, socket, target, timeout=600):
    deadline = time.time() + timeout
    while time.time() < deadline:
        replayed = psql(bin_dir, socket, "postgres", "SELECT pg_last_wal_replay_lsn()")
        if replayed and lsn(replayed) >= target:
            return replayed
        time.sleep(1)
    sys.exit(f"standby did not replay to {target:X} within {timeout} s")


def masked(page):
    if page == bytes(PAGE):
        return page
    lower, upper = struct.unpack_from("<HH", page, 12)
    if 24 <= lower <= upper <= PAGE:
        return page[:lower] + bytes(upper - lower) + page[upper:]
    return page


def compare_file(a, b):
    """(pages compared, differing page numbers, trailing new pages) over all segments of one relation fork.

    After a crash, the primary may keep pages that were added to the file (smgrextend) but never initialised under
    WAL before the crash; the standby never sees them. Such trailing pages must be all-zero (PageIsNew); any other
    extra page, and any differing common page, is a failure."""
    pages, diff, trailing = 0, [], 0
    segments = sorted(a.parent.glob(a.name + ".*"), key=lambda p: int(p.suffix[1:]) if p.suffix[1:].isdigit() else -1)
    for seg_index, seg in enumerate([a] + [s for s in segments if s.suffix[1:].isdigit()]):
        other = b.parent / seg.name
        da, db = seg.read_bytes(), other.read_bytes() if other.exists() else b""
        common = min(len(da), len(db))
        longer = da if len(da) > len(db) else db
        for i in range(common, len(longer), PAGE):
            if longer[i:i + PAGE] == bytes(PAGE):
                trailing += 1
            else:
                diff.append(f"{seg.name} block {seg_index * (1 << 30) // PAGE + i // PAGE}: extra non-new page on "
                            f"{'primary' if longer is da else 'standby'}")
        for i in range(0, common, PAGE):
            pages += 1
            if masked(da[i:i + PAGE]) != masked(db[i:i + PAGE]):
                diff.append(f"{seg.name} block {seg_index * (1 << 30) // PAGE + i // PAGE}")
    return pages, diff, trailing


def main():
    ap = argparse.ArgumentParser()
    for name in ("bin", "primary-socket", "standby-socket", "primary-data", "standby-data", "standby-log"):
        ap.add_argument("--" + name, required=True)
    ap.add_argument("--primary-port")
    ap.add_argument("--standby-port")
    a = ap.parse_args()
    if a.primary_port:
        PORTS[a.primary_socket] = a.primary_port
    if a.standby_port:
        PORTS[a.standby_socket] = a.standby_port
    target = lsn(psql(a.bin, a.primary_socket, "postgres", "SELECT pg_current_wal_lsn()"))
    replayed = wait_replay(a.bin, a.standby_socket, target)
    print(f"WAL_CHECK: standby replayed to {replayed}")
    log = Path(a.standby_log).read_text(errors="replace")
    bad = [l for l in log.splitlines() if re.search(r"inconsistent page|PANIC", l)]
    if bad:
        print("\n".join(bad[:20]))
        sys.exit("WAL_CHECK FAIL: wal_consistency_checking reported a mismatch")
    if psql(a.bin, a.standby_socket, "postgres", "SELECT pg_is_in_recovery()") != "t":
        sys.exit("WAL_CHECK FAIL: standby is not in recovery")
    indexes = []
    for db in psql(a.bin, a.primary_socket, "postgres",
                   "SELECT datname FROM pg_database WHERE datallowconn ORDER BY 1").splitlines():
        rows = psql(a.bin, a.primary_socket, db,
                    "SELECT am.amname, c.relname, pg_relation_filepath(c.oid) FROM pg_class c "
                    "JOIN pg_am am ON am.oid = c.relam WHERE c.relkind = 'i' AND am.amname IN "
                    "(" + ",".join(f"'{x}'" for x in AMS) + ") ORDER BY 1, 2")
        indexes += [(db, *r.split("|")) for r in rows.splitlines() if r]
    subprocess.run([f"{a.bin}/pg_ctl", "-D", a.primary_data, "-m", "fast", "-w", "stop"], check=True,
                   capture_output=True)
    control = subprocess.run([f"{a.bin}/pg_controldata", a.primary_data], capture_output=True, text=True,
                             check=True).stdout
    final = lsn(re.search(r"Latest checkpoint location:\s+(\S+)", control).group(1))
    wait_replay(a.bin, a.standby_socket, final)
    psql(a.bin, a.standby_socket, "postgres", "CHECKPOINT")
    subprocess.run([f"{a.bin}/pg_ctl", "-D", a.standby_data, "-m", "fast", "-w", "stop"], check=True,
                   capture_output=True)
    total_pages, failures, per_am, total_trailing = 0, [], {}, 0
    for db, am, rel, path in indexes:
        pages, diff, trailing = compare_file(Path(a.primary_data) / path, Path(a.standby_data) / path)
        total_pages += pages
        total_trailing += trailing
        per_am[am] = per_am.get(am, 0) + 1
        if diff:
            failures.append(f"{db}.{rel} ({am}): {len(diff)} differing: {diff[:5]}")
    if failures:
        print("\n".join(failures))
        sys.exit(f"WAL_CHECK FAIL: {len(failures)} of {len(indexes)} indexes differ between primary and standby")
    print(f"PASS: WAL_CHECK standby replay with wal_consistency_checking=all; {len(indexes)} indexes "
          f"({', '.join(f'{k} {v}' for k, v in sorted(per_am.items()))}), {total_pages} common pages identical "
          f"(free-space hole masked); {total_trailing} trailing never-initialised (all-zero) pages on one side")


if __name__ == "__main__":
    main()
