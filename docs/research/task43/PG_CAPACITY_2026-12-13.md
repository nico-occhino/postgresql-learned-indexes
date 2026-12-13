# PostgreSQL execution budget, 13 December 2026

Operational planning only. Use the existing scheduler evidence and tools/pg_capacity.py.
Averages refer to nodes delivered to new PostgreSQL jobs after contention, not CPU cores
requested. No access to A13 outputs. Assume its concurrent resource and file demand
continues. Reserve the existing PostgreSQL workload separately.

## Observations

* First 12 completed sensitivity windows in the 18:14 audit (26494956, 58, 60, 62,
  64, 65, 66, 68, 69, 71, 73, 75). Requested 159 node-hours of 569 for all 33.
  PBS walltime 18.821 h on one node each, hence 18.821 node-hours total, cput 21.129
  CPU-hours. Summed runtime ledgers give 7.563 h prefix reconstruction and 10.972 h
  evaluated batches including maintenance. Residual 0.286 h covers startup, shutdown,
  persistence and other uninstrumented work. Construction and query-only portions are
  not separately identifiable there. About 0.72 GB, 180 files. Do not extrapolate these
  IVFFlat timings to other arms. HNSW b20 had 8,195 s of prefix cost alone.
* D-PG descriptive rerun 26424103–127, 25 jobs, 65 node allocations at 24 h originally
  requested (1,560 node-hours). START to END from job.log multiplied by S, including
  repeated full replay for every query part. CPU consumption unavailable in those logs.
  Query phase includes EXPLAIN, exact oracles, warm-up, evaluation and logging.
  Updates include writes, maintenance, ANALYZE and verification. Residual includes
  setup, server lifecycle and output persistence. No isolated persistence timer.

| Arm | S | Actual node-h | Initial DB batch | Update phase | Query phase | Residual |
|---|---:|---:|---:|---:|---:|---:|
| DLI-best | 1 | 20.76 | .03 | .57 | 20.08 | .09 |
| DLI-best | 2 | 43.69 | .07 | 1.49 | 41.69 | .45 |
| DLI-best | 4 | 117.81 | .15 | 3.11 | 113.41 | 1.14 |
| HNSW | 1 | 6.59 | .01 | .96 | 5.61 | .01 |
| HNSW | 2 | 18.48 | .05 | 4.50 | 13.82 | .12 |
| HNSW | 4 | 37.85 | .03 | 6.18 | 31.45 | .19 |

D-PG measured output 4.58 GB in 880 files. M-PG 1M builds 26375533–38 provide
unfiltered per-arm scheduling proxies. The code records the initial, 20-update and
final 1,000-query phase separately in seconds. In particular CLI and C-CLI update
phases were 4,719 and 17,334 s. These are engineering budgets, not A12 estimates.

## Forward forecast

Reference uses those final-batch query phase times on all 20 snapshots without discount
for smaller corpora. Vary only the query phase by 0.6× and 1.4× for stress scenarios.
For HNSW with deletes substitute 8,200 s reconstruction for W1 update timing.
Charge 120 s startup plus initial build and linear prefix through each window's end.
Split at 22 h after multiplying the entire raw projection by 1.5, rounding requested
hours up. The 24 h limit is absolute. An unsplittable batch needs query partitioning
or a separately frozen reconstruction design. No silent retries or extensions.

| Component | Central node-hours | Basis and limitation |
|---|---:|---|
| W3–W5 nonstatic | 1,580 | 32 panel streams, 136 windows requesting 2,412 h |
| A9 compatible nonstatic | 2,530 | 50 streams, 210 windows requesting 3,890 h |
| A14.3 CLI / C-CLI | 384 / 549 | D-PG query phase scaled by M-PG final query ratio, full M-PG build per part, 4/8/8 parts per arm |
| Matched HNSW S=2,4 | 56 | four prior D-PG part times |
| Static (18 streams) | 864 | placeholder reserve of 48 h across multiple windows per stream, uncalibrated |
| Proposed feasibility | 150 | request ceiling, not an expectation |
| **Total** | **6,113** | **4,242–7,954 scenario range, not a confidence interval** |

No native metric work, 100M execution, queue overhead, retries, or secondary analysis
included. A14.3 part counts need confirmation before primary freeze. This is a capacity
model, not a job list. December 15 00:00 UTC start, finish rounded to the hour.
The January 3 target is treated conservatively as January 3 00:00 UTC.

| Average net nodes | Available node-h | Fast | Central | Slow |
|---:|---:|---|---|---|
| 10 | 4,560 | Jan 1 | Jan 9 | Jan 17 |
| 15 | 6,840 | Dec 26 | Dec 31 | Jan 6 |
| 20 | 9,120 | Dec 23 | Dec 27 | Dec 31 |
| 30 | 13,680 | Dec 20 | Dec 23 | Dec 26 |

Target 20 delivered nodes. At that rate the slow case leaves about 58 hours of slack.
A 20% loss from a nominal 20 nodes leaves 16, below the slow-case requirement.
Reforecast after the pilots and first complete long windows. Protect multi-node placements
early, fill gaps with independent jobs. Run A12 after freeze alongside execution. Static
rebuilds, 4-node placement and serial C-CLI maintenance are critical. Escalate projected
overrun to the author before changing families. Keep January 3–10 for recovery and review.

Capacity allowance from observed output sizes, excluding data already retained and private
scratch. Budget 0.5 GB and 25 files per single-node window, 0.25 GB and 50 files per
distributed part. At 346 nonstatic windows, 72 provisional static windows and 44 distributed
parts this is 220 GB and 12,650 files plus pilots. No persistent database snapshots planned.
NFS showed 470 TiB and 12.86 billion inodes free filesystem-wide. The quota RPC failed,
so user limits remain unknown. Stage writes succeeded. Check for EDQUOT and free space
between small dispatch groups, stop on any failure, never reclaim another study's files.
