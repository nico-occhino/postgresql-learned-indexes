# Dynamic SISAP23 comparison protocol

This protocol records the measured Qdrant workload and defines the PostgreSQL comparison. PostgreSQL v0.1 has a persistent buffer and one frozen learned level. A native multi-level generation, selective rebuild and publication validation are required for the temporal DLI measurements.

## Reference workload

The original Qdrant benchmark ran at revision `47ddac824db106014c47e3b56a439d514e921b81`. Its source and artifacts establish the following settings. The [reference manifest](../qdrant_dynamic_300k_reference.json) preserves the small artifact hashes and the observed publication sequence.

| Field | Original Qdrant workload |
|---|---|
| Corpus | Canonical SISAP23 LAION CLIP-768 300K subset, Float16 source, cosine, source rows 0–299999 in order |
| Logical IDs | One-based source IDs 1–300000 |
| Insertion | Six ordered batches of 50,000 vectors |
| Query cohorts | Float32 source query rows 0–999 before updates and 0–99 after updates |
| Mutation | Same-vector upserts of IDs 1–128, followed by deletes of IDs 129–256 |
| Router | 548 buckets, sample 32,768, hidden width 512, 30 epochs, seed 42 |
| DLI | Buffer 50,000, geometric arity 2, requested 2,000 candidates |
| Observed output per publication | 50K, 100K, 150K, 50K, 100K, 300K. Cumulative 750K |

The first run observed DLI Recall@10/30 of 0.7625/0.7253 and p50/p95 of 6.900/12.483 ms before updates. All 100 measured post-update queries used exact fallback. The separate rerun at `a1c891046…` used learned search for all 100 post-update queries and reported recall 0.784/0.751667 and p50/p95 6.873/9.907 ms. These are distinct runs and search modes. The original static and DLI maintenance timers measure different intervals. The original post-update reference filtered the official top 1,000. PostgreSQL will regenerate truth from all live rows at every checkpoint. The archived reports are `research/dli/SISAP23_300K_FIRST_RUN.md` and `research/dli/DLI_POST_UPDATE_STUDY.md` in the Qdrant worktree.

## PostgreSQL setup

1. Use the canonical corpus and query hashes in the manifest. Preserve the source IDs and convert each input through the same `halfvec(768)` COPY path for all methods. Warm each method with separate queries and verify the stored values and IDs at each checkpoint. Qdrant normalization and storage remain a numerical qualification.
2. Maintain independent equivalent tables for the DLI candidate, frozen static LMI, incremental IVFFlat, incremental HNSW and a heap with no ANN index. Record DLI bootstrap and initial index builds as separate events. Build the PostgreSQL IVFFlat control after the first 50K rows so it learns actual centroids. Then keep its centroids fixed through all later batches. Freeze static LMI routing before the controlled stream and record whether its training had access to future indexed points.
3. After each insert batch, record identically defined pre-maintenance and post-maintenance checkpoints, with quiescent writes while measuring quality. For DLI record whether the buffer drained and the level populations before and after each publication. Commit the same logical mutation sequence on all tables. Add vector-changing and non-indexed-column updates, distribution shift, and recovery as separate workload arms with their own exact references.
4. Compute exhaustive SQL cosine neighbors over the entire live corpus at each checkpoint. Reject any exact plan with ANN and require the named ordered index scan for every timed ANN setting. Archive raw IDs, distances, mismatch classifications for ties, underfill, fallback counts, candidate coverage when observable, and selected versus actually scored postings. Preserve returned recall against SQL truth and report official-reference overlap where that reference applies.
5. Tune probes, graph search effort and DLI budget on the disjoint validation panel of source rows 1000–1039. Keep the original Qdrant query rows intact for descriptive cross-engine reporting. Freeze the fastest qualifying configuration at each common joint recall target before running held-out queries. Report targets with no qualifying point and retain the full Pareto frontiers. Record model-cache mode and timing boundaries with each run.
6. Record per-query p50/p95/p99, builds, insert/update/delete throughput, index and heap bytes, WAL deltas, memory, buffer and I/O counters, native plans and phase times. Include separate training, posting construction and publication timings for maintenance. Record overlap with readers and actual lock waits. Use repeated, fixed-seed randomized or interleaved method order with documented warm-up and cache conditions. Keep each run in an immutable, checksummed output root with code and runtime identity.

## Execution gates

The software first has to demonstrate a native multi-level search, safe replacement with repeated publication, preservation of untouched levels, recovery before and after publication, and correct visibility during supported maintenance. A bounded 10K validation run should then check plan and coverage evidence, repeated maintenance, latency collection and manifest reconciliation. Proceed through 100K and 300K only after those gates. The accepted static 10M run already provides full-scale static evidence. Any new cluster job requires a runtime estimate, node-local capacity check and an independent artifact validator.

The current offline geometric plan reproduces the six recorded Qdrant level and output counts. It selects from supplied occupancies and has no role in publishing an index. PostgreSQL dynamic measurements are pending.

## Temporal protocol gates

The E1 and E1R comparison follows the audited Sommerová archive's source
rules. G0, the earlier PostgreSQL 10K job and job 25794264 are distinct
reference controls. Native Gate A first requires two durable learned levels,
rollback/recovery, selective page preservation and actual occupied-router
reuse. Run the 10K, 100K, 300K and 1M temporal gates in order. The 300K
stage keeps the original six 50K input batches and mutation/query IDs. The
faithful scheduler may drain inside a batch, and its observed event count
must be reported. The 1M resource pilot precedes any new 10M submission.
See [dli_10m/DLI_10M_PREREGISTRATION.md](DLI_10M_PREREGISTRATION.md) and
[dli_10m/DLI_10M_RESOURCE_PLAN.md](DLI_10M_RESOURCE_PLAN.md).

## Verified local 300K reference

The canonical SISAP23 corpus and query raw data match the archived Qdrant
SHA-256 values. The 300K input preparation produced all six stored-halfvec
Float64 references plus the post-delete reference. The local PostgreSQL
18.6 unindexed heap independently returned 1,380 ordered top-30 results,
including the 1,000 original Qdrant pre-update and 100 post-update queries.
All seven sampled exact plans used a sequential scan. Every top-30 set
matched the Float64 reference. The largest independently rescored
rank-distance delta was 9.94e-8.

The checked artifacts are under the ignored local results directory.
The exact manifest pins data and drivers. This is the reference for
subsequent local measurements. New temporal 10M submission follows the
local 300K correctness and resource assessment, with MetaCentrum used for
the full-scale run.

[Local exact manifest](../../../native/dli/experiments/verified_temporal300k_exact.json)

## Local incremental controls

The IVFFlat control bootstrapped 548 lists on 50,000 rows and maintained the
same index over all five later ordered batches and the original mutation
stream. The completed run passed 4,140 observation and 21 named plan checks.
Its full validation and shared-query grid, events, WAL deltas and file sizes
are in the compact manifest. This was one serial local run with a fixed
configuration order. Timings from the archived Qdrant process have different
boundaries. HNSW used its own disposable local cluster and the same exact
references. Temporal AM measurements remain a separate gate.

[Incremental IVFFlat manifest](../../../native/dli/experiments/verified_temporal300k_ivfflat.json)

The HNSW control used m=16 and ef_construction=128, with ef_search of 40,
100 and 200. It passed all 4,140 observations and 21 named plans. Both ANN
methods preserve their complete validation and test grids. Their timings
include planning and execution of the backend SELECT and exclude result
serialization to the client. The reported insert/build intervals time the
statements within PostgreSQL and omit commit and follow-up ANALYZE. The
sampled 300K plans hit shared buffers. These runs do not establish
cold-cache behavior. Small low-priority correctness checks shared the WSL
host during some HNSW insert intervals.

[Incremental HNSW manifest](../../../native/dli/experiments/verified_temporal300k_hnsw.json)

The frozen LMI control used the same data snapshots and query panels, the
format-4 stored halfvec cosine path, and the pinned 548-bucket Qdrant v3
router. It passed 4,140 result checks and 21 named plans. This run set
model caching on, with five warm-up queries distinct from both panels.
Its training sample predates the workload and may include future rows
from the stream. Cache-off runs and candidate coverage were outside this
single-run control. [Frozen LMI manifest](../../../native/dli/experiments/verified_temporal300k_lmi.json)

## Reproduce the native local arms

Build the pinned disposable runtime with the native regression. Run the
existing exact reference preparation first. From the project root in WSL,
set PYTHONPATH as needed for the isolated Psycopg 3.2.13 install and use
the CPU PyTorch/FAISS environment with the pinned trainer:

    bash native/dli/tests/run_wsl.sh --learned --corruption
    bash native/dli/experiments/run_native300k.sh "$runtime" "$inputs" "$exact" \
      "$warmup_copy" "$new_run_directory" "$python"

Pass --retrain for E1R, in a separate cluster. The launcher creates a
unique archive directory and runs a second validator against the accepted
exact output. Five distinct warm-up queries are excluded from timing.
Timed query settings are interleaved in a fixed seeded order. Candidate
counts are from EXPLAIN samples outside timed queries. Production
compaction runs under the same locks as the explicit synchronous trainer
handoff, so reported maintenance time includes blocking for training.

With extension 0.3, pass --training-chunk-rows to use bounded training
messages and a node-local temporary matrix. The fixture compared the
same 5K generation in full and bounded mode and verified the input hash,
sample-order hash, trained bytes and actual model publication.
