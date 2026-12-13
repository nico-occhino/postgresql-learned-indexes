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

## 21:51 UTC update on 13 December — baseline before primary dispatch

The author relayed independent capacity through 10 January for F-PG matched cleanup,
A12-PG with the harness proxy separate, A14.3-PG, W3–W5 and five cosine A9 datasets,
conditional on completing execution by 3 January. The earlier 20-node target is
a scenario only. The author selected PostgreSQL first for independent checks if A13 continues
into January. No fixed concurrent node count is implied.

A12-PG and matched cleanup were frozen in 5ed3331. Confirm the remaining
protocols with exact lists and outputs by 20 December. See peer-interfaces/DEC16.md and DEC20.md. Use synthetic.zip for
format tests only. Share no analyzer code, derived measurements or expected
answers. Exchange only approved specifications, synthetic inputs, input lists,
raw locations, checksums and status through the author. Each party commits its
own analyzer and output hashes before either opens peer output.

### Placement and storage

All new requests exclude zenon, halmir and turin using cl_zenon=False,
cl_halmir=False and cl_turin=False even with a cluster allowlist.
Require one cluster and processor model for the distributed comparison.
The 21:45 UTC account quota cache on 13 December showed brno2 at 178.744328 GB
of 4294.967296 GB, 347620 files of 2500000 soft. Praha5-elixir had only
1.258292 GB and 10000 files soft. Reserve brno2 for existing work. The author selected
plzen1 or vestec1-elixir for new primary outputs and logs. Prefer plzen1 for
its larger quota. Read the current user line for the selected filesystem in
/var/cache/motd.users between groups. The 21:45 UTC cache listed five files on
each, byte usage as a dash. Do not treat missing usage as measured zero.
Before and between dispatch groups check current user bytes and file counts,
project the next group's demand, reserve concurrent A13 headroom with the
author, check previous logs for EDQUOT and test a small write in our new
output directory. Hold if quota is unknown, insufficient or a write fails.
Do not inspect A13 files. No primary submissions authorized here.

### Weekly reporting and schedule risk

Baseline zero new primary jobs and zero delivered primary node-hours. No measured
primary delivery rate yet. Report on 20 and 27 December and 3 January, then review
on 10 January. Count actual execution seconds overlapping the week times allocated
nodes divided by 3600, including running portions, failed work and reconstruction.
Divide by elapsed hours for net average nodes. Show useful completed windows and
failed time separately. Exclude queues, analysis, feasibility and other campaigns.
Reprice outstanding windows from timings by arm and topology. Report unknown if
PBS history is incomplete. Alert immediately if the forecast crosses 3 January.

Removing the separate 150 node-hour feasibility ceiling leaves 4092 / 5963 / 7804
primary node-hours. These estimates retain the static placeholder. The table assumes
no earlier work, uninterrupted delivery and a 3 January 00:00 UTC deadline.

| Average nodes | From Dec 15, 456 h | From Dec 20, 336 h | Dec 20 central margin | Dec 20 slow margin |
|---:|---:|---:|---:|---:|
| 10 | 4560 | 3360 | −2603 | −4444 |
| 15 | 6840 | 5040 | −923 | −2764 |
| 20 | 9120 | 6720 | +757 | −1084 |
| 30 | 13680 | 10080 | +4117 | +2276 |

From 20 December central demand averages 17.75 nodes and slow demand 23.23.
Under proposed A14.3 then W3–W5 then A9 priority, A9 would carry the central
shortfall at 10 or 15 nodes. At 10 nodes the slow case also threatens W3–W5.
Run eligible cells in parallel after authorization. No automatic family cuts.
