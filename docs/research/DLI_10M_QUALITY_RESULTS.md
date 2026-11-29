# Temporal DLI query quality at 10.12M: results (job 25859979)

**Verdict (test set, decision rules frozen in
[PREREGISTRATION_TEMPORAL_QUALITY.md](PREREGISTRATION_TEMPORAL_QUALITY.md)):**

- **R1a supported.** The multi-level penalty reproduces in PostgreSQL. PostgreSQL E1 needs
  **2.35×** the work of Qdrant's static LMI with the same bucket total to reach mean
  Recall@30 = 0.90 (paired 95% CI [1.88, 3.19]; lower bound > 1.5). Qdrant's own E1
  measured 2.40× [2.03, 2.79].
- **R1b inconclusive**, as the power note anticipated. PostgreSQL E1 / Qdrant E1 work at
  target = **0.979** [0.802, 1.300]. The lower bound is inside the [0.80, 1.25]
  equivalence interval; the upper bound exceeds it by 0.05. This is not evidence of a
  difference: the point estimate is 2% below Qdrant.
- **R2: no detectable recall difference at any budget.** PostgreSQL − Qdrant mean
  Recall@30 lies between −0.011 and +0.002 at the ten budgets; every 95% CI contains 0
  (widest [−0.033, +0.014] at 10K).

**Interpretation.** Two independent implementations of the same algorithm, with
separately trained routers, independent storage engines and different scoring code,
build the same Bentley–Saxe topology and produce work–recall curves that agree within
about one recall point and a few percent of work at every budget. The ~2.4× penalty of E1
over a single static LMI is therefore a property of the E1 design (several independently
routed levels under one global budget with the code-faithful aⁱ⁻¹ priority), not an
artifact of the Qdrant implementation.

## Provenance

| Item | Value |
|---|---|
| Job | `25859979.pbs-m1.metacentrum.cz`, node `haldan11`, 8 CPUs / 192 GiB / 400 GiB SSD, PBS exit 0, walltime 2:47:37, CPU 3:36:22, PBS memory 126.4 GiB |
| Source | `d8d4bc745209`; stage `stage-temporal-quality-d8d4bc745209.PvZxAQOi`, manifest `b9bff244…` |
| Native binary | `vector.so` `ec88687c…`, byte-identical to the validated job 25840511 (with SIF, runtime, Python, wheels) |
| Data | SISAP23 10,120,191 × 768 Float16, `f5868d6e…` |
| Quality inputs | manifest `03157f6f…`; Qdrant Emma-path cohorts reproduced bit for bit (val 900–931, test 9000–9255); official top-30 gold |
| Qdrant reference | job 25827532, `E1/frontier/rows.jsonl` `a52570bf…` (fixture `tests/fixtures/qdrant_emma_10m_e1_rows.jsonl`) |
| Archive | MetaCentrum `postgresql-native-temporal-dli-20261121/runs/25859979.pbs-m1.metacentrum.cz/`; local copy `results/dli-10m-quality/` (ignored); `ARTIFACTS.SHA256` and `DRIVER.SHA256` verify on both machines |

## Validation

- Driver, independent replay and quality validator all passed: 2,024 publications
  replayed, three exhaustive SQL score-order audits (0 tie permutations), 288 queries ×
  10 budgets complete, timed IDs equal traced IDs everywhere, work ≥ budget and monotone,
  zero fallbacks, named index on every budget, sequential exact plan.
- PostgreSQL exact SQL vs official gold: mean top-30 overlap 0.99987 (test), 1.0 (val).
  Work at target against exact SQL equals the official-gold value (79,889).
- Topology: learned levels 220,000 / 4,400,000 / 5,500,000 in 100 / 1,000 / 10,000
  buckets, 191 buffered rows; 206 trainings and 1,818 router reuses, as in Qdrant.

## Curves (test, 256 queries, official gold)

| Budget | PG work | Qdrant work | PG R@30 | Qdrant R@30 | Δ R@30 [95% CI] | PG p50 / p95 ms |
|---:|---:|---:|---:|---:|---:|---:|
| 10K | 12,652 | 12,493 | 0.669 | 0.679 | −0.010 [−0.033, +0.014] | 14.3 / 18.1 |
| 20K | 22,489 | 22,566 | 0.766 | 0.776 | −0.011 [−0.030, +0.008] | 20.8 / 24.4 |
| 40K | 42,342 | 42,790 | 0.846 | 0.851 | −0.005 [−0.021, +0.011] | 34.6 / 39.5 |
| 57K | 59,423 | 59,704 | 0.880 | 0.878 | +0.002 [−0.014, +0.017] | 45.9 / 51.5 |
| 80K | 82,565 | 82,628 | 0.903 | 0.901 | +0.002 [−0.015, +0.017] | 62.1 / 69.3 |
| 113K | 115,734 | 115,626 | 0.920 | 0.928 | −0.007 [−0.022, +0.005] | 84.3 / 91.8 |
| 160K | 162,496 | 162,612 | 0.937 | 0.944 | −0.007 [−0.020, +0.005] | 116.6 / 127.2 |
| 226K | 228,569 | 228,451 | 0.951 | 0.957 | −0.006 [−0.019, +0.005] | 161.6 / 174.7 |
| 320K | 322,658 | 322,566 | 0.960 | 0.968 | −0.009 [−0.021, +0.002] | 227.5 / 243.6 |
| 640K | 642,266 | 642,450 | 0.975 | 0.981 | −0.005 [−0.018, +0.004] | 453.3 / 480.4 |

Work at target (R@30 = 0.90): PostgreSQL E1 79,889; Qdrant E1 81,580; Qdrant static
34,023. Buffer share of work at target ≤ 0.24% (191 rows). PostgreSQL exact SQL: p50
2,348 ms, p95 2,375 ms. Latencies are server-side and descriptive; no cross-engine speed
ratio is computed (different timer boundaries and hardware).

Validation set (32 queries, secondary): PG 33,617 vs Qdrant 29,482 work at target;
R1a 2.32 [1.49, 3.47] and R1b 1.14 [0.77, 1.73], both inconclusive, as expected from 32
queries (24% of R1a resamples fell outside the measured range).

## Engineering observations

- **Default planner:** still a sequential scan; every measurement used the forced named
  index path (audit §6).
- **Page census:** 2,039,405 unclassified unreachable pages out of 4,905,316 — identical
  to job 25828450's count. The drained-buffer leak (audit §2) is deterministic.
- **Resources:** ingestion 7,827 s (2.2 h, vs 5.0 h on alfrid2 in 25840511: same binary,
  different node); index 37.4 GiB; maintenance WAL 214.4 GiB; sampled cgroup peak
  124.7 GiB; work directory peak 104.7 GiB. Quality phase 1,401 s (exact 678 s).

## Memory footprint and maintenance

**Descriptive measures outside the preregistered estimands.**
The analysis uses completed, gate-passing archives and verifies
checksums on MetaCentrum before reading the logged metrics.
Tables show one uninterrupted full replay per workload and panel.
The derived JSON also records the shorter completed R3 prefix
replays and each job's own PBS accounting. Their repeated batches
are excluded from the full-replay totals.

### 10.12M temporal quality

The empty-index DDL was untimed. Each logged publication after
that build drained 5,000 rows. Its `maintenance_ms` covers
training or reuse, publication and commit. Heap INSERT runs
before this timer. The final 191 buffered rows had no timed
publication. The existing 7,827.49 s combined insert and
maintenance value is a wider elapsed interval. The first
publication took 1.98 s and is included below as a post-build
operation. The query-order seed was 20261122.

| Arm | PBS job | Timed publications | Maintenance total / mean, s | Initial build, s | Index bytes, measured | B/live tuple | PBS peak GiB, whole job |
|---|---|---:|---:|---:|---:|---:|---:|
| E1 | 25859979 | 2,024 | 7,740.66 / 3.824 | — | 40,184,348,672 | 3,970.7 | — |

### R3 Insert-only and Shift, seed 20261121

The R3 per-batch timer includes COPY, index maintenance,
live-ID reconciliation, size and WAL checks, and DLI census capture. Query evaluation
is outside the timer. Totals exclude batch 0. Its elapsed
time and the separately timed control index DDL are shown
in different columns. All four Insert-only arms shared
job 26041873 and finished at 1,000,000 live rows. Each
Shift panel used one job for E1 and E1R, finishing at
900,508 live rows. Shift times are comparable between arms
within the same job. The panel replays ran on different nodes.

| Workload / panel | Arm | PBS job | Post-build batches | Maintenance total / mean, s | Batch 0 / index DDL, s | Index bytes, measured | B/live tuple | PBS peak GiB, whole job |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Insert-only / test | E1 | 26041873 | 20 | 439.14 / 21.96 | 31.69 / — | 3,991,576,576 | 3,991.6 | — |
| Insert-only / test | IVFFlat | 26041873 | 20 | 46.56 / 2.33 | 6.63 / 4.41 | 1,638,924,288 | 1,638.9 | — |
| Insert-only / test | HNSW default | 26041873 | 20 | 4,061.24 / 203.06 | 149.74 / 147.53 | 2,031,820,800 | 2,031.8 | — |
| Insert-only / test | HNSW m=4 | 26041873 | 20 | 1,333.03 / 66.65 | 35.89 / 33.61 | 2,035,122,176 | 2,035.1 | — |
| Shift / MQ | E1 | 25940234 | 19 | 404.06 / 21.27 | 8.73 / — | 3,466,838,016 | 3,849.9 | — |
| Shift / MQ | E1R | 25940234 | 19 | 1,645.75 / 86.62 | 46.85 / — | 3,533,135,872 | 3,923.5 | — |
| Shift / IDS | E1 | 26077003 | 19 | 641.82 / 33.78 | 14.76 / — | 3,466,838,016 | 3,849.9 | 52.61 |
| Shift / IDS | E1R | 26077003 | 19 | 3,374.22 / 177.59 | 101.82 / — | 3,533,135,872 | 3,923.5 | 52.61 |
| Shift / OOD | E1 | 26077010 | 19 | 1,778.80 / 93.62 | 98.27 / — | 3,466,911,744 | 3,850.0 | 51.73 |
| Shift / OOD | E1R | 26077010 | 19 | 8,041.58 / 423.24 | 49.03 / — | 3,533,062,144 | 3,923.4 | 51.73 |

### Why the E1 main fork is larger

**Descriptive ownership audit.** The current graph costs about
**1,643 B per live tuple**, including its metapage. About 59% of
the allocated main fork lies outside that graph on both completed
scales. The largest non-serving category is unclassified
unreachable pages, followed by the learned posting reuse pool.

| Main-fork category | 10.12M pages | 10.12M bytes | 10.12M B/live | 1M R3 pages | 1M R3 bytes | 1M R3 B/live |
|---|---:|---:|---:|---:|---:|---:|
| Allocated | 4,905,316 | 40,184,348,672 | 3,970.7 | 487,253 | 3,991,576,576 | 3,991.6 |
| Current graph and metapage | 2,029,502 | 16,625,680,384 | 1,642.8 | 200,661 | 1,643,814,912 | 1,643.8 |
| Unclassified unreachable | 2,039,405 | 16,706,805,760 | 1,650.8 | 200,551 | 1,642,913,792 | 1,642.9 |
| Reusable learned posting pool | 835,407 | 6,843,654,144 | 676.2 | 85,039 | 696,639,488 | 696.6 |
| Protected fallback | 1,002 | 8,208,384 | 0.8 | 1,002 | 8,208,384 | 8.2 |
| Pending retirement | 0 | 0 | 0 | 0 | 0 | 0 |

Page counts come from the measured native census in the
checksum-verified archives for jobs 25859979 and 26041873.
Bytes and per-tuple values are derived from 8,192-byte pages
and the final live row counts. The current graph includes
learned and mutable posting pages, the buffer anchor, and
the current model, level-directory and hierarchy pages.
Protected fallback remains a separate reachability category.
The raw 10.12M and R3 relation files were unavailable in their
run archives.

**One serving copy.** The released
[posting layout](../../native/dli/fork/dli_postings.c) stores
1,536 bytes of Float16 coordinates and a 6-byte TID per slot.
The 1,544-byte halfvec datum includes an 8-byte header that
the posting does not store. With 112 bytes of page and posting
headers, five slots fit and leave a 370-byte free gap on a full
page. The following derived fill is the fraction of the
five available slots occupied by live postings. The two growth
ledgers supply the populations and the native census supplies
the allocated posting pages.

| Reachable posting pages | Postings per page | Slot fill | Mean free gap, B/page | Allocated B/live posting |
|---|---:|---:|---:|---:|
| 10.12M learned, 2,028,576 pages | 4.9887 | 99.774% | 387.39 | 1,642.10 |
| 10.12M mutable tail, 39 posting pages | 4.8974 | 97.949% | 528.15 | 1,672.71 |
| 1M learned, 200,434 pages | 4.9892 | 99.783% | 386.69 | 1,641.96 |

**Retained local replay, measured.** A stopped 300K-class
planner fixture still had both physical relation segments.
The offline reader followed the hierarchy selected by its
saved generation-61 native census, walked each bucket and the
mutable chain, and matched their page counts to that census.
Its 60,042 reachable learned posting pages held 300,000
physical slots and 299,744 non-tombstoned slots. That is 4.9922
non-tombstoned slots per page, 99.845% live-slot fill and
99.930% physical-slot fill. Of those pages, 59,954 had the
370-byte free gap of a full page. Measured free gaps ranged
from 370 to 6,538 bytes and averaged 375.39 bytes. The buffer
had 128 non-tombstoned slots on 26 posting pages. These are
physical counts. Heap visibility was not rescanned. The page
headers attribute 59,059 of 59,426 unclassified pages to
superseded mutable buffers and the remaining 367 to stale
hierarchy, directory and model pages. There were zero
unclassified learned posting pages.

**What the merge history leaves.** The 10.12M ledger records
27,146,189 learned-page retirement events and 26,310,782
consumptions from the reuse pool. Their difference is exactly
835,407 pages, matching the final census. These are lifecycle
events, so a reused block can contribute more than once.
The 1M replay similarly records 1,795,339 retirements and
1,710,300 consumptions, leaving 85,039 reusable pages.

In the released allocator, each 5,000-row drain supersedes one
mutable anchor and 1,000 posting pages. The first buffer stays
fallback-protected. Thus the 2,024 publications imply
**2,025,023 superseded buffer pages** outside the current graph
and fallback, or **16,588,988,416 bytes**. That accounts for
99.29% of the unclassified category, leaving 14,382 pages
without a measured physical type breakdown. For 1M, the same
calculation gives 199,199 superseded-buffer pages and a
1,352-page remainder. In both runs the entire allocation also
reconciles as three initial pages, mutable posting extensions
including the final tail, and the sum of logged publication
`new_pages`. The local physical split corroborates the buffer
attribution. The large-run counts by stale metadata type and
per-page free-gap distributions remain unavailable.

**Reclamation boundary.** The measured releases recycle
retired **learned** posting extents with generation-aware
grants. Their VACUUM path can tombstone heap TIDs, while these
unclassified buffer and metadata blocks lack the grants the
allocator requires. Reusing retired blocks also leaves the
allocated relation size intact until blocks can actually be
returned or the relation rewritten. Later engineering commits
`b658474`, `c97983c` and `9400b52` add typed retirement and
reuse for drained buffer chains, anchors and obsolete
generation metadata. Those changes are outside the measured
benchmark releases. This audit does not establish their
full-scale footprint or recover arbitrary legacy orphan blocks.
[Reclamation design](DLI_POSTING_RECLAMATION.md)

[Audit script](../../tools/audit_dli_page_footprint.py) and
[derived census JSON](DLI_E1_PAGE_FOOTPRINT.json), SHA-256
`28145848d2dabcadff3b568bdeabc3d61c0385a20b952555ae01c506a203915b`.
The JSON records the archive manifests, saved local census,
and physical segment hashes. The archive analysis ran on
MetaCentrum and only derived counters were transferred.
The retained relation was read offline without starting PostgreSQL.

### Measurement limits and Qdrant comparison

- **Index allocation.** The PostgreSQL values are measured final
  `pg_relation_size` main-fork bytes. They include index-local
  model, buckets and postings for DLI and physically allocated
  pages, including reusable or unreachable pages. Separate
  fork and side-relation totals were unavailable. Every included
  run had a measured main-fork value, so no topology estimate
  was substituted.
- **Heap.** Physical heap bytes and bytes per live tuple were
  unavailable for every included run. R3 used separate equivalent
  heaps for the arms. Heap and query/input relations are excluded
  from the reported index numbers.
- **Peak memory.** A dash means that current PBS history did not
  supply `resources_used.mem`. The values shown cover the whole
  job, shared across its arms. The earlier provenance table
  preserves the historical 10.12M PBS capture separately.
- **Pending scope.** Eight release or retry CLI jobs had no
  accepted archive at extraction. The DLI-best validation pilot
  is outside this primary-run summary.

Qdrant reports lower maintenance time for incremental E1 and
DLI-best than for S-LMI and IVF rebuilt after every plan batch.
PostgreSQL's Insert-only IVFFlat keeps its initial centroids and
is maintained by insertion. On the same job it took 2.33 s per
batch, versus E1's 21.96 s and default HNSW's 203.06 s. There
is no repeated-rebuild comparator in this PostgreSQL run.
Qdrant's topology estimate puts DLI below IVF and HNSW in
index overhead. PostgreSQL's measured E1 main fork is larger
than both on Insert-only. Allocated relation pages and logical
topology estimates account for different storage, so this is
a difference in observed direction under the respective definitions.
[Qdrant results §4](https://github.com/nico-occhino/qdrant/blob/d0d3d32029e38a7ce8d3a15fbe7aadbcaecb120c/research/dli/final_benchmark/RESULTS_PRIMARY.md#4-memory-footprint-and-maintenance-descriptive-not-preregistered-estimands)

[Read-only analysis script](../../native/dli/experiments/report_space_maintenance.py)
and [derived JSON](PG_SPACE_MAINTENANCE.json). JSON SHA-256
`a85722a093bcc1974e34a155166806485d9957189fc0b5beea3880dd79eeaeeb`. The script takes the temporal and CLI run roots and
writes the derived result to stdout.

## Limits

One run per engine, independent training draws, so R1b cannot separate training variance
from implementation effects. Float32 queries are cast to halfvec in PostgreSQL; Qdrant
scores Float32 queries against Float16 storage. 256 test queries; no repeated runs. No
static comparator was built in PostgreSQL: R1a uses Qdrant's `static_flat` on the same
queries, which is justified by the matched curves above but is still a cross-engine
reference.
