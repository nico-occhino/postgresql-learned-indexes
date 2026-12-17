# A13-PG 10M trial: measured costs

17 December 2026. Design: [REHEARSAL_2026-12-17.md](REHEARSAL_2026-12-17.md), jobs: [JOBS_2026-12-17.md](JOBS_2026-12-17.md).
Costs only, one run per arm on mixed AMD nodes. These are not thesis results and support no comparison between arms.

| Arm | Job | Whole job | First 9.5M rows | Next 500,000 rows | Index at 10M | Peak of the main backend |
|---|---|---|---|---|---|---|
| HNSW | 26585387 | 30 min | 949 s | 281 s | 20.2 GB | 38.6 GB |
| E1 | 26585385 | 98 min | 4,326 s | 385 s | 32.6 GB | 38.1 GB |
| DLI-best | 26585386 | 129 min | 5,652 s | 544 s | 31.4 GB | 36.6 GB |
| CLI | 26585389 | 109 min | 4,297 s | 372 s | 0.15 GB | 18.8 GB |
| IVF/5 | 26585388 | 156 min | 3,283 s | 3,222 s (rebuild) | 16.4 GB | 35.9 GB |
| C-CLI | 26585390 | running | | | | |

The five finished jobs: exit 0, output checksums verified, saved and restored archives identical, all gates of the design passed,
live set of the second step equal to batch 0 of the plan (`799d5246…`). Backend peaks include touched shared buffers (16 GB).
E1, DLI-best, HNSW and IVF logs contain "Cgroup memsw limit exceeded" although nothing was stopped; the cluster's memory figure
reached the full request there and is not used to size the 100M jobs.

## Finding: eight training threads on eight CPUs stall
The slowest DLI-best publications (528 s, 476 s, and 204 s for only 10,000 rows) all trained a new model. At 3M rows locally the
same kinds of step took 262 s, 25–36 s and 7 s, without stalls. A local test pinned to 8 CPUs (small router, 10,000 rows, 10 epochs):

| Other busy processes | 4 threads | 8 threads |
|---|---|---|
| 0 | 0.31 s | 0.29 s |
| 1 | 0.31 s | 42.2 s |
| 3 | 0.55 s | 58.5 s |

The trial used 8 threads, my choice; the released runs used 4. This explains the stalls but was not measured inside the cluster
jobs. CLI training (2,646 s) may be affected as well. Load times of E1, DLI-best and CLI above are therefore upper values.
**The 100M protocol must use fewer threads than CPUs (4, as released).** No gate or answer depends on this.

## Finding: routing is scalar
When a level first fills, every row is routed by the new model: 1.02M rows took 149 s locally with 1,000 buckets. The next level
has 10,000 buckets. C-CLI compares each row with 1,855 centroids in the same scalar code. Both matter at 100M.

The driver now also writes every publication with its phase times (`events.jsonl`).
