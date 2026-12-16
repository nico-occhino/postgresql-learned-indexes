"""Cap runs of the verified page-reuse snapshots (protocol B2). Prints the plan. Submits only with --dispatch.

F is the byte sum of the stopped data directory without pg_wal, read from the snapshot archive, as in M-PG.
"""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile

BASE, MIB = 423_067_648, 1 << 20
KNOB = {"e1": 28000, "dli_best": 20000}


def footprint(snapshot):
    total = 0
    with tarfile.open(snapshot) as tar:
        for member in tar:
            if member.isfile() and "pg_wal" not in Path(member.name).parts:
                total += member.size
    return total


def caps(total):
    """ceil_MiB(B + f * F) for f = 1, 1/2 and 1/4, in exact integers."""
    return [(f"1/{d}", -(-(BASE * d + total) // (d * MIB)) * MIB) for d in (1, 2, 4)]


def verified(build, arm):
    subprocess.run(["sha256sum", "-c", "--quiet", "SHA256SUMS"], cwd=build, check=True)
    config = json.loads((build / f"config-{arm}.json").read_text())
    gates = json.loads((build / arm / "gates.json").read_text())
    if config.get("page_reuse") is not True or config["mode"] != "mpg-build" or gates["pass"] is not True:
        raise ValueError("not a verified page-reuse build")
    snapshot, = build.glob("snapshot-*.tar")
    return snapshot


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("arm", choices=KNOB)
    for name in ("build", "stage", "out", "root"):
        p.add_argument(name, type=Path)
    p.add_argument("--dispatch", action="store_true")
    a = p.parse_args()
    total = footprint(verified(a.build, a.arm))
    recorded, = a.build.glob("nodes/*.F-bytes.txt")
    if int(recorded.read_text().split()[0]) != total:
        raise ValueError("the build recorded a different F")
    receipts = a.out / "mpg-submissions.tsv"
    if f"\tmpg-eval\t{a.arm}\t" in receipts.read_text():
        raise ValueError("cap runs of this arm were already submitted")
    for fraction, limit in caps(total):
        print(a.arm, "F", total, "f", fraction, "cap MiB", limit // MIB)
        if not a.dispatch:
            continue
        select = (f"select=1:ncpus=8:mem={limit // MIB}mb:scratch_ssd=100gb:cpu_vendor=amd:cluster=elmu1"
                  ":cl_zenon=False:cl_halmir=False:cl_turin=False")
        log = a.out / "logs" / f"mpg-eval-{a.arm}-{fraction.replace('/', 'of')}"
        job = subprocess.check_output(
            ["qsub", "-l", select, "-l", "walltime=04:00:00", "-o", f"{log}.out", "-e", f"{log}.err", "-v",
             f"IN={a.stage},OUT_ROOT={a.out},LMI_ROOT={a.root},BUILD={a.build},ARM={a.arm},KNOB={KNOB[a.arm]},"
             f"EXPECT_LIMIT={limit}", "task43_mpg_eval.pbs"], cwd=a.stage, text=True).strip()
        with receipts.open("a") as f:
            f.write(f"{job}\tmpg-eval\t{a.arm}\t{fraction}\t{limit}\tF={total}\t{dt.datetime.now(dt.timezone.utc):%FT%TZ}\n")
        print(job)


if __name__ == "__main__":
    main()
