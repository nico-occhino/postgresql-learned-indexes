# Comparison evidence status

The verified PostgreSQL 10K preflight is a v5 single-level control. At 32
probes its buffered Recall@10 was 0.942 and its drained result was 0.858 on
12 timed queries. The whole-index drain took 9.25 seconds on that run.
The independent oracle, named plans and archive checks passed.
The full-scale single-level run completed with 2,520 observations and 24
plan checks. Draining took 4h 37m and generated a 14.97 GiB WAL LSN delta.
See the [10.12M results](DLI_10M_RESULTS.md) for the scope and resource evidence.

The original Qdrant 300K run and its revised post-update run stay distinct.
Qdrant's original pre-update Recall@10/30 was 0.7625/0.7253. The first
post-update panel used exact fallback across all 100 queries. The later
rerun used learned search in all 100. See DYNAMIC_EXPERIMENT_PROTOCOL.md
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
artifact hashes are preserved in the local manifests. The temporal DLI
candidate now serves its initial buffer through the access method. It
still needs verified serving publication and selective maintenance before
a cross-method temporal conclusion or new MetaCentrum submission.
See the [exact reference](../../native/dli/experiments/verified_temporal300k_exact.json),
[IVFFlat results](../../native/dli/experiments/verified_temporal300k_ivfflat.json)
[HNSW results](../../native/dli/experiments/verified_temporal300k_hnsw.json) and
[frozen LMI results](../../native/dli/experiments/verified_temporal300k_lmi.json).

## Go or no-go for the new MetaCentrum campaign

The local sources, exact references and three incremental controls are
reproducible from their archived hashes. Each ANN control passed 4,140
observations and 21 named plan checks. The six 50K stages plus the deletion
stage establish control behavior at the required scale.

The temporal DLI fixture validates the stored candidate graph and its
bounded recovery cases. The AM serving callbacks, occupied-destination
maintenance through that API and VACUUM integration still need a full local
correctness and maintenance run. Measurements of native selective write cost,
training work, retained index size, reclaimable pages and blocking remain
necessary for the 10M allocation. The temporal MetaCentrum campaign is
therefore a no-go at this checkpoint.
