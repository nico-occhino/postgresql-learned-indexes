# Comparison evidence status

The verified PostgreSQL 10K preflight is a v5 single-level control. At 32
probes its buffered Recall@10 was 0.942 and its drained result was 0.858 on
12 timed queries. The whole-index drain took 9.25 seconds on that run.
The independent oracle, named plans and archive checks passed.
The full-scale single-level run completed with 2,520 observations and 24
plan checks. Draining took 4h 37m and generated a 14.97 GiB WAL LSN delta.
See the [10.12M results](dli_10m/DLI_10M_RESULTS.md) for the scope and resource evidence.

The original Qdrant 300K run and its revised post-update run stay distinct.
Qdrant's original pre-update Recall@10/30 was 0.7625/0.7253. The first
post-update panel used exact fallback across all 100 queries. The later
rerun used learned search in all 100. See dli_10m/DYNAMIC_EXPERIMENT_PROTOCOL.md
and qdrant_dynamic_300k_reference.json for benchmark revisions and hashes.

## Local SISAP23 300K PostgreSQL controls

The exact reference matched independent Float64 cosine on the stored
halfvec coordinates for all 1,380 queries. Each approximate method used
the same six input batches, mutation IDs and exact query references. The
following results use the 1,000 source queries at the full 300K checkpoint
before mutation.

| Method | Effort | Recall@10 | Recall@30 | p50 (ms) | p95 (ms) | p99 (ms) |
|---|---:|---:|---:|---:|---:|---:|
| IVFFlat | 4 probes | 0.8364 | 0.8036 | 2.86 | 5.32 | 6.46 |
| IVFFlat | 16 probes | 0.9588 | 0.9447 | 11.32 | 18.35 | 22.91 |
| IVFFlat | 64 probes | 0.9904 | 0.9870 | 44.35 | 57.53 | 63.41 |
| HNSW | ef_search 40 | 0.9638 | 0.9440 | 2.13 | 3.05 | 3.73 |
| HNSW | ef_search 100 | 0.9827 | 0.9761 | 4.28 | 6.49 | 7.59 |
| HNSW | ef_search 200 | 0.9916 | 0.9865 | 7.68 | 12.25 | 14.21 |
| Frozen LMI | 8 probes | 0.8827 | 0.8553 | 6.04 | 10.72 | 13.11 |
| Frozen LMI | 32 probes | 0.9660 | 0.9549 | 19.00 | 29.55 | 34.22 |
| Frozen LMI | 128 probes | 0.9930 | 0.9902 | 70.72 | 95.71 | 106.19 |

At the validation thresholds of 0.95 Recall@10 and 0.92 Recall@30, the
fastest qualifying points were IVFFlat at 16 probes, HNSW at ef_search
100 and frozen LMI at 32 probes. Their independent 1,000-query medians
were 11.32 ms, 4.28 ms and 19.00 ms, with recall as reported above. The narrower
HNSW point at 40 passed the looser 0.90/0.88 validation target. Selecting it
after observing the test panel would overstate the comparison.

| Method | Initial index build at 50K (s) | Last 50K insert (s) | Last insert WAL LSN delta (bytes) | Index at 300K (bytes) |
|---|---:|---:|---:|---:|
| IVFFlat | 13.23 | 3.71 | 166,704,656 | 494,288,896 |
| HNSW | 39.29 | 340.50 | 1,951,242,656 | 611,057,664 |
| Frozen LMI | 15.17 | 17.19 | 166,643,792 | 496,926,720 |

The frozen-LMI index used the pinned Qdrant v3 768-to-512-to-548 native
model and the format-4 cosine path with model caching explicitly enabled.
The frozen training sample may include rows later in the insertion stream.
The cache-off mode was outside this incremental control. Its insert time
includes actual per-vector learned assignments.

These were single sequential WSL runs over the same stored representations.
Latency is backend statement time. The sampled full-size plans reported
zero shared reads. They establish a local query and maintenance trade-off.
The complete configuration grids, post-mutation outcomes, named plans and
artifact hashes are preserved in the local manifests. The controls ran separately from the native E1 workload below.
See the [exact reference](../../native/dli/experiments/verified_temporal300k_exact.json),
[IVFFlat results](../../native/dli/experiments/verified_temporal300k_ivfflat.json)
[HNSW results](../../native/dli/experiments/verified_temporal300k_hnsw.json) and
[frozen LMI results](../../native/dli/experiments/verified_temporal300k_lmi.json).

## Verified native 300K E1

The native E1 run processed six ordered 50K batches with a committed
publication at each 5K boundary. It used the same stored vectors, original
1,000 pre-update queries, original 100 post-update queries, and separate
40 validation queries as the accepted exact/control archives. The input,
binary, trainer and driver hashes are recorded in the
[E1 manifest](../../native/dli/experiments/verified_temporal300k_e1.json).

The validator reconciled 60 publications, 4,140 timed observations, 35
sampled plans (28 named routes and 7 default-planner samples) and 14
exhaustive query audits. The full-route trace scored every live entry with
zero fallback at all seven checkpoints. The final learned populations were
25,000 and 275,000 with an empty buffer at the end of ingestion.

| Candidate budget | Recall@10 | Recall@30 | p50 (ms) | p95 (ms) | p99 (ms) |
|---|---:|---:|---:|---:|---:|
| 2,000 | 0.6050 | 0.5886 | 7.19 | 12.42 | 15.37 |
| 8,000 | 0.8009 | 0.7754 | 15.97 | 21.94 | 25.16 |
| 32,000 | 0.9420 | 0.9280 | 40.70 | 57.78 | 60.94 |

These are the held-out results before mutation. On the separate validation
cohort, the highest budget reached 0.9475 Recall@10 and 0.9317 Recall@30.
It qualified at the 0.90/0.88 target. No measured E1 point passed the
0.95/0.92 validation target, so the stricter comparison has no E1 operating
point. The 32K budget scored 32,107 physical entries in the sampled 300K
plan. After mutations this setting reached 0.9230/0.9117 on the 100-query
panel at a 40.01 ms median.

There were seven training events and 53 exact model-root/hash reuses.
The 85,000 selected training points took 12.24 seconds of sampling,
clustering, and model fitting. The maintainer assigned 550,000 entries and
wrote 2,275,000 learned postings because it also copied retained destination
members. Combined maintenance took 90.10 seconds and advanced the WAL
insert LSN by 3.35 GiB. The sum of 5K insertion batches was 16.10 seconds
including their commits and excluding maintenance. The final index reached
3.94 GiB with retired pages preserved.

The first attempt reached 300K and failed the post-update physical
candidate assertion. PostgreSQL's AUTO cleanup left 300,128 scored
postings for 299,872 live rows. Running VACUUM with INDEX_CLEANUP ON on
the stopped attempt's disposable cluster removed 256 dead index entries.
The corrected full run then passed with 299,872 scored entries. The
independent heap remains the visibility and score reference.

## Verified native 300K E1R

Always-retrain passed the same 60 publication, 4,140 observation,
35 plan and 14 exhaustive checks. Geometric level populations matched E1.
It trained 60 models on 1,905,000 cumulative samples, assigned all
2,275,000 output entries and ran for 499.29 seconds of maintenance.
Sampling, clustering and model fitting accounted for 262.48 seconds.
The final index measured 3.96 GiB and maintenance advanced the WAL
insert LSN by 3.37 GiB. E1 reduced maintenance elapsed by about 82%
and reduced assignments by 75.8% on the same write schedule.

| Candidate budget | Recall@10 | Recall@30 | p50 (ms) | p95 (ms) | p99 (ms) |
|---|---:|---:|---:|---:|---:|
| 2,000 | 0.6174 | 0.5926 | 4.56 | 9.62 | 12.52 |
| 8,000 | 0.7993 | 0.7743 | 8.75 | 16.56 | 20.11 |
| 32,000 | 0.9537 | 0.9418 | 26.98 | 41.75 | 53.30 |

At 32K E1R qualified at the 0.95/0.92 validation target. Its separate
test median was 26.98 ms, compared with 11.32 ms for IVFFlat at 16 probes,
4.28 ms for HNSW at ef_search 100, and 19.00 ms for cached frozen LMI at
32 probes. At the looser 0.90/0.88 validation target both E1 and E1R
selected 32K. E1's test median was 40.70 ms. E1R reached 0.9350/0.9283
on the post-update panel at a 32.98 ms median. These are descriptive
single-run timings on the same local host. Router shape and bucket
population, cache order and other process activity can affect latency.
The full grids and timings are in the
[E1R manifest](../../native/dli/experiments/verified_temporal300k_e1r.json).

All seven default-planner samples in each temporal arm chose a sequential
scan. Named temporal timings use the deliberately forced ordered native
path. The planner currently costs a conservative full-index visit. Before
query deployment, calibrate its cost against active posting pages,
the candidate budget, and the cost of sorting those candidates.

## 10M gate

The 5.5M canonical E1 rehearsal passed its independent replay and three
exhaustive SQL comparisons. The first level-four publication took
2:20:46. The final index was 134.47 GiB and sampled scratch peaked at
181.00 GiB. PBS reported memory-plus-swap pressure at the 128 GiB
reservation. The full 10.12M experiment remains pending a resource and
recovery decision. The rehearsal establishes neither 10M recall nor
latency at a tunable ANN operating point.
[Resource plan](dli_10m/DLI_10M_RESOURCE_PLAN.md)
