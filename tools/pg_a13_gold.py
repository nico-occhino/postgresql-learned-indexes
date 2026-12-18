"""Exact answers for the scale study, computed once and shared by all arms.

Usage: pg_a13_gold.py CORPUS QUERIES SET COUNT CONFIG OUT. CONFIG gives the stream and the evaluated batches. Each file
gold-SET-bNN.json holds, per query, the exact top 30 by (distance, ID) over the stored Float16 rows and the IDs within the
tie width. The arms check every file against its SHA-256 and a full SQL scan on a few queries.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from tools.pg_a13 import DIM, Gold, count


def main(corpus, queries, name, number, config, out):
    cfg, out = json.loads(Path(config).read_text()), Path(out)
    vectors = np.memmap(corpus, dtype="<f2", mode="r").reshape(-1, DIM)
    panel = np.fromfile(queries, "<f4").reshape(-1, DIM)[:int(number)]
    gold = Gold(vectors, panel)
    sums = []
    for b in cfg["eval"]:
        n = count(cfg["stream"], b)
        data = json.dumps(dict(set=name, batch=b, live=n, queries=len(panel), answers=gold.advance(n))).encode()
        path = out / f"gold-{name}-b{b:02}.json"
        path.write_bytes(data)
        sums.append(f"{sha256(data).hexdigest()}  {path.name}\n")
        print(path.name, n, flush=True)
    (out / f"gold-{name}.sha256").write_text("".join(sums))


if __name__ == "__main__":
    main(*sys.argv[1:])
