"""Post-hoc checksums for an F-PG window killed at walltime (execution-only note of 8 December 2026; as Qdrant A14.6).

    python3 -I fpg_recover.py WINDOW_DIR JOB_ID

For a finished PBS job whose window directory has no SHA256SUMS (killed before the job script hashed its outputs):
a batch is **complete** when the runner wrote its evaluated `runtime.jsonl` line, which it writes only after every row
of that batch (rows are flushed one by one); a batch with rows but no runtime line is **half-written and excluded**.
Writes SHA256SUMS over every file (as the job script would have) and RECOVERY.json with the admitted batches. If the job
script already wrote SHA256SUMS before PBS ended it, that manifest is verified and kept (RECOVERY.json records this).
Refuses a directory that already has RECOVERY.json, or a job that is still running.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main():
    d, job = Path(sys.argv[1]).resolve(), sys.argv[2]
    if (d / "RECOVERY.json").exists():
        raise SystemExit("already recovered")
    job_sums = (d / "SHA256SUMS").exists()
    if job_sums:  # the job script hashed its outputs before PBS ended it: keep and verify that manifest
        for line in (d / "SHA256SUMS").read_text().splitlines():
            digest, name = line.split(maxsplit=1)
            if sha(d / name.strip().removeprefix("./")) != digest:
                raise SystemExit("job-written SHA256SUMS does not verify: " + name)
    state = subprocess.run(["qstat", "-x", "-f", job], capture_output=True, text=True).stdout
    if "job_state = F" not in state:
        raise SystemExit("job is not finished")
    (run,) = [p for p in (d / "run").iterdir() if p.is_dir()]
    complete = [json.loads(l)["batch"] for l in (run / "runtime.jsonl").open()
                if not json.loads(l).get("replay_only")]
    with_rows = sorted({json.loads(l)["batch"] for l in (run / "rows.jsonl").open()})
    half = [b for b in with_rows if b not in complete]
    if len(half) > 1 or (half and complete and half[0] != max(complete) + 1):
        raise SystemExit(f"unexpected rows outside the completed prefix: {half}")
    if complete != list(range(complete[0], complete[0] + len(complete))) if complete else False:
        raise SystemExit("completed batches are not contiguous")
    record = {"kind": "walltime", "job": job, "admitted_batches": complete, "excluded_half_written": half,
              "rule": "a batch is admitted iff its evaluated runtime.jsonl line exists",
              "sha256sums": "written by the job (kept, verified)" if job_sums else "post-hoc"}
    (d / "RECOVERY.json").write_text(json.dumps(record, indent=1) + "\n")
    if not job_sums:
        files = sorted(p for p in d.rglob("*") if p.is_file() and p.name != "SHA256SUMS")
        (d / "SHA256SUMS").write_text("".join(f"{sha(p)}  ./{p.relative_to(d)}\n" for p in files))
    print(json.dumps(record))


if __name__ == "__main__":
    main()
