"""Training must not stall beside a busy server process (10M trial, 17 December 2026).

Usage: a13_thread_stall.py THREADS CPUS. Trains a small router on THREADS threads, pinned to CPUS CPUs, once alone and once
with one busy process on the same CPUs. Fails if the busy run is more than three times slower.
"""
import os
import subprocess
import sys
import time

import torch

threads, cpus = int(sys.argv[1]), int(sys.argv[2])
own = sorted(os.sched_getaffinity(0))[:cpus]  # a cluster job does not own CPUs 0 to 7
assert len(own) == cpus, own
os.sched_setaffinity(0, own)
torch.set_num_threads(threads)


def train():
    torch.manual_seed(1)
    x, y = torch.randn(10000, 768), torch.randint(0, 10, (10000,))
    model = torch.nn.Sequential(torch.nn.Linear(768, 128), torch.nn.ReLU(), torch.nn.Linear(128, 10))
    opt, loss = torch.optim.Adam(model.parameters()), torch.nn.CrossEntropyLoss()
    start = time.perf_counter()
    for _ in range(10):
        for i in range(0, 10000, 256):
            opt.zero_grad()
            loss(model(x[i:i + 256]), y[i:i + 256]).backward()
            opt.step()
    return time.perf_counter() - start


alone = train()
busy = subprocess.Popen(["sh", "-c", "while :; do :; done"])  # inherits the pinning
try:
    loaded = train()
finally:
    busy.kill()
print(f"threads={threads} cpus={cpus} alone={alone:.2f}s busy={loaded:.2f}s")
sys.exit(0 if loaded <= 3 * alone + 0.5 else 1)
