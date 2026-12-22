"""Prepare one window of the scale study.

config DESIGN ARM WINDOW GOLD_DIR GOLD_SHA256   prints the driver configuration of one arm and window
corpus CONFIG SOURCE OUT                         copies the rows that this window reads to local disk

The local corpus keeps every row at its global position. Rows that the window must not read are holes, so they read as zero
vectors, and the driver and the trainer reject zero vectors.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

ROW, CHUNK = 768 * 2, 64 << 20


def require(condition, label):
    if not condition:
        raise ValueError(label)


def configure(design, arm, window, gold_dir, gold_sums):
    windows = list(design["windows"].values())
    require(windows[0]["low"] == 0 and all(a["high"] == b["low"] for a, b in zip(windows, windows[1:])), "windows are not contiguous")
    cfg = design["common"] | design["arms"][arm] | design["windows"][window] | {"arm": arm}
    # "snapshot" marks a window that only splits a long one: it saves its state after a batch without an evaluation
    require(cfg.pop("snapshot", False) != (cfg["high"] - 1 in cfg["eval"]), "a window must end at an evaluated batch or be marked as a snapshot")
    sums = dict(reversed(line.split()) for line in gold_sums.splitlines() if line)
    wanted = [f"gold-{s}-b{b:02}.json" for s in dict.fromkeys((cfg["set"], "val")) for b in cfg["eval"]]
    require(sorted(sums) == sorted(wanted), "the hashes of the exact answers do not match the design")
    return cfg | {"gold_dir": gold_dir, "gold_sha256": sums}


def rows_read(cfg):
    """(first, end) zero-based rows. CLI's trainer may read any live row; the other arms read only the rows they insert."""
    size = lambda b: cfg["stream"]["first"] + b * cfg["stream"]["step"]
    end = size(cfg["high"] - 1)
    return (0 if cfg["low"] == 0 or cfg["arm"] in ("cli", "ccli") else size(cfg["low"] - 1)), end


def copy_rows(source, target, first, end, workers=8):
    """Copy rows first to end - 1 to the same offsets of a sparse file. Returns the SHA-256 of the local bytes."""
    low, high = first * ROW, end * ROW
    src, dst = os.open(source, os.O_RDONLY), os.open(target, os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        require(os.fstat(src).st_size >= high, "the corpus is shorter than this window")
        os.ftruncate(dst, high)

        def part(at):
            stop = min(high, at + CHUNK)
            while at < stop:
                data = os.pread(src, stop - at, at)
                require(data, "short read")
                require(os.pwrite(dst, data, at) == len(data), "short write")
                at += len(data)
        with ThreadPoolExecutor(workers) as pool:
            list(pool.map(part, range(low, high, CHUNK)))
        os.fsync(dst)
        h = sha256()
        for at in range(low, high, CHUNK):
            h.update(os.pread(dst, min(high, at + CHUNK) - at, at))
        return h.hexdigest()
    finally:
        os.close(src)
        os.close(dst)


if __name__ == "__main__":
    if sys.argv[1] == "config":
        design, arm, window, gold_dir, sums = sys.argv[2:]
        print(json.dumps(configure(json.loads(Path(design).read_text()), arm, window, gold_dir, Path(sums).read_text())))
    else:
        config, source, target = sys.argv[2:]
        first, end = rows_read(json.loads(Path(config).read_text()))
        print(json.dumps(dict(first_row=first, end_row=end, sha256=copy_rows(source, target, first, end))))
