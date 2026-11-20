# MetaCentrum SISAP23 10.12M readiness

## Authoritative inputs

The accepted Qdrant SISAP23 generation is the one referenced by the final matched evaluation's LMI marker for `sisap23-matched-final-20261028-01`. The marker attests a single 10,120,191-point LMI segment and the producing commit. The generation and manifest SHA-256 values, Float16 source corpus and Float32 query hashes, and frozen model pins are in [sisap10m_router_pin.json](sisap10m_router_pin.json).

I read the router and state from that segment's `vector_index`, verified the remote and imported file digests, and converted the Qdrant v3/router_format=1 parameter tensors with `qdrant_router.py`. The pinned source preprocessing is cosine-normalized. The network is 768 → 512 → 3,162, trained on 250,000 samples with seed 42 for 30 epochs. The converted file is 8,063,352 bytes and carries a distinct native SHA-256. No model weight bytes are tracked in Git. PostgreSQL rebuilds assignments and retains the independent stored-halfvec scoring contract described in [SISAP300K.md](SISAP300K.md).

## Compute-node preflight

PBS received job `25749156.pbs-m1.metacentrum.cz` (4 CPUs, 8 GB RAM, 16 GB SSD scratch, 30-minute walltime). The active Tier 3B job remained untouched. The scheduler showed candidate nodes with multiple terabytes of registered SSD scratch capacity and sufficient CPU/RAM. Actual allocated space and filesystem type are recorded by the job. Persistent NFS holds inputs and final evidence, and the PostgreSQL cluster and query work are on the node-local allocation.

The frontend's native PostgreSQL tooling reported 17.11. The deployment supplies a checksum-pinned Ubuntu 26.04 SIF and the same PostgreSQL 18.6/pgvector 0.8.7 binaries tested in the 300K run. The SIF has SHA-256 `98676ee2f06dc4ff7a1ad67f1ce23e9520e4c324db5d4610a64dea1d16aaee85`. The contained `postgres --version` and `psql --version` both executed successfully before submission. The first `qsub` invocation rejected a carriage return in the script. The corrected deployment has LF-only PBS files, checksummed in a separate staging directory.

The bounded job uses a 30,000-row sequential corpus prefix and original query rows 20–39 for warm-up and 1000–1011 for checks. It verifies the full accepted query file digest, records the copied prefix digest and tests both cache modes with 64 and 3,162 probes. Exact, IVFFlat and HNSW have separate plan checks. The independent exhaustive Float64 oracle uses the 30,000 staged stored-halfvec values. The validator preserves strict result IDs, compares exact SQL and the oracle, requires the cache modes to return identical ordered IDs and checks differing all-bucket positions for identical SQL distance bits. The preflight's latencies are diagnostic. This prefix cannot establish 10M retrieval performance or index build feasibility.

For reproduction, stage the pinned SIF, the PostgreSQL runtime archive, the imported native model, the JSON pin, the PBS script, its Python and SQL files and their shared helpers, with `DEPLOYMENT.SHA256` in a new staging directory. From a dedicated run root containing `runs/`, submit:

```bash
qsub -v "SISAP10M_ACCEPTED_ROOT=$ACCEPTED_ROOT,SISAP10M_STAGE=$STAGE" \
  "$STAGE/run_sisap10m_preflight.pbs"
```

A run is accepted after the batch job exits successfully and the results directory contains `COMPLETE`, `validation.json` and matching `ARTIFACTS.SHA256` entries. An unsuccessful run leaves diagnostic files and a `FAILED` marker when the shell can archive them.

## Full-scale gate

The 300K correctness and reproducibility checks passed for both precisions. HNSW led both matched-recall targets and LMI's halfvec build and index were smaller. The 10M study can test how that trade-off changes with scale. Linear scaling of observed data files suggests roughly 121 GB of halfvec database files or 295 GB of Float32 files for the same four-relation layout, before input, WAL or build working space. Those are planning estimates. The full run needs separate resource budgets per precision, a verified scratch/resumption strategy, and an independent exact oracle over all 10,120,191 rows. The local parallel IVFFlat failure keeps the first verified build path serial. Historical Qdrant outputs remain separate from the new PostgreSQL run.

## Observed preflight result

PBS reported finished state, exit status 0, 61 s wall time, 58 s CPU and 1,666,424 KiB of peak job memory on an AMD EPYC 9474F node. The job used XFS on `/scratch/local.ssd`. The physical filesystem showed 59.16 TB available during the check. That figure describes the shared device's free space, and the job allocation was 16 GB.

All seven plan checks and the independent 12-query oracle passed. Both model cache modes produced identical ordered IDs. Both 3,162-probe traces scored every one of the 30,000 postings with zero fallbacks and with zero changed score-order positions. Every archived file passed SHA-256 verification after job completion and again after transfer. The compact evidence is in [verified_sisap10m_preflight.json](verified_sisap10m_preflight.json). The raw archive is under `results/sisap10m-preflight/25749156.pbs-m1.metacentrum.cz`.

## Full halfvec run protocol

The full job has a separate driver in [run_sisap10m_full.pbs](run_sisap10m_full.pbs). It requires all 10,120,191 rows and the accepted corpus SHA-256. PostgreSQL setup, queries, and NumPy oracle run entirely on node-local SSD. Each job stores one precision. It independently rebuilds IVFFlat with 3,162 lists, HNSW with m=16 and ef_construction=128, and the frozen native LMI with 3,162 buckets. Each index build is serial. The same warm-up, validation and test rows from the 300K protocol are used with new exact scores for this corpus. Each track preserves its independent top 30 for the later precision comparison.

Halfvec requests 8 CPUs, 128 GB RAM, 300 GB SSD scratch and 24 hours. The workload uses eight threads for the independent oracle, 12 GB PostgreSQL shared buffers and 56 GB maintenance work memory. The estimates leave headroom for the 15.54 GB source corpus, binary COPY, heaps and indexes, WAL, and transient sort files. Actual time and memory remain to be measured. The Float32 driver is implemented and checked, with a larger SSD gate. Its full allocation decision follows the halfvec resource evidence.

The full driver was exercised in both precision modes on a 4,000-row prefix from the accepted corpus, using all 26 configurations and 120 measured queries per precision. Each run passed the independent oracle, named-plan, cache and all-bucket score checks. Both fixtures are marked as smoke runs in their input metadata. Offline revalidation of the saved 300K artifacts produced a byte-identical manifest after sharing the validator with the full driver. Neither test estimated 10M latency.

## Full halfvec run: results and audit

### Run identity and reproducibility

PBS job `25751324.pbs-m1.metacentrum.cz` completed on `farin1.grid.cesnet.cz` in 16:04:48 with exit status 0. It ran the full, non-smoke 10,120,191-row Float16 corpus. The deployed PostgreSQL implementation revision was `ec8f5177c9a788bc486ab935f3041d91785f9f55` on `feature/native-static-lmi`; PostgreSQL was 18.6 and the benchmark build used pgvector 0.8.7 plus the native LMI extension. The job requested 8 CPUs, 128 GiB RAM, 300 GiB node-local SSD and 24 hours. The host was an AMD EPYC 9554; PostgreSQL and the query workload ran on XFS node-local SSD.

The full source corpus SHA-256 is `f5868d6e002a6e73aea47491ee040a70a151406fe9e4552292428e2bfe0616e5`; submission-time deployment and scheduler hashes are retained in [sisap10m_full_submission.json](sisap10m_full_submission.json). the complete query file SHA-256 is `1693d873816217cbcca29dba031443497c0158372c8b622428aa11f3ae4ef992`. The run verified the corpus count, rehashed its copied input and recorded the query copy digest. It used the accepted Qdrant 768→512→3,162 frozen router, not the distinct 548-bucket 300K model. The Qdrant router and state hashes, converted native model hash, accepted generation and manifest hashes, split IDs, configuration, per-query observations, plans, numerical audits and full validation/Pareto summary are preserved in [verified_sisap10m_full.json](verified_sisap10m_full.json). All job output files remain in the ignored `results/sisap10m-full/25751324.pbs-m1.metacentrum.cz` archive. The local copy was checked against every entry in `ARTIFACTS.SHA256`; PBS state, job artifacts and the validator all report success.

The experiment ran 20 warm-up queries (source rows 20–39), then measured 26 configurations over the same 120 evaluation queries: 40 validation queries (1000–1039) and 80 held-out test queries (2000–2079). Each configuration therefore has 120 recorded observations, split into 40 validation and 80 test results; warm-up results are excluded. The fixed sweep was IVFFlat probes 4–512, HNSW `ef_search` 40–320, and LMI probes 16–3,162 with the index-local model cache independently off and on. All methods used the same halfvec corpus, cosine distance and original Float32 query source converted to the recorded query representation. The exact relation has no ANN index and supplies the PostgreSQL ground truth for this complete 10M database. A separate blocked Float64 oracle exhaustively evaluated the stored-halfvec corpus for the measured queries.

### Held-out test performance

The following table selects the lowest validation-p50 configuration meeting each joint Recall@10/30 target, then reports that already-selected point on test. Latency is server-side per-query latency; the full per-query distributions and frontiers are in the JSON manifest.

| Validation target | Method | Selected setting | Test Recall@10 | Test Recall@30 | Test p50 ms | p95 ms | p99 ms |
|---|---|---:|---:|---:|---:|---:|---:|
| 0.90 / 0.88 | Exact SQL | exhaustive | 1.0000 | 1.0000 | 4,900.499 | 6,835.744 | 7,213.374 |
| 0.90 / 0.88 | HNSW | `ef_search=80` | 0.9238 | 0.9313 | 4.058 | 5.994 | 9.171 |
| 0.90 / 0.88 | IVFFlat | `probes=16` | 0.9363 | 0.9388 | 68.908 | 99.202 | 111.659 |
| 0.90 / 0.88 | LMI, cache off | `probes=16` | 0.9175 | 0.9154 | 55.867 | 73.868 | 82.399 |
| 0.90 / 0.88 | LMI, cache on | `probes=16` | 0.9175 | 0.9154 | 54.650 | 75.613 | 85.537 |
| 0.95 / 0.92 | Exact SQL | exhaustive | 1.0000 | 1.0000 | 4,900.499 | 6,835.744 | 7,213.374 |
| 0.95 / 0.92 | HNSW | `ef_search=80` | 0.9238 | 0.9313 | 4.058 | 5.994 | 9.171 |
| 0.95 / 0.92 | IVFFlat | `probes=16` | 0.9363 | 0.9388 | 68.908 | 99.202 | 111.659 |
| 0.95 / 0.92 | LMI, cache off | `probes=64` | 0.9800 | 0.9746 | 188.138 | 233.241 | 251.854 |
| 0.95 / 0.92 | LMI, cache on | `probes=64` | 0.9800 | 0.9746 | 198.958 | 250.490 | 268.853 |

The target labels above are **validation** thresholds, not test guarantees. At the stricter target, validation selected HNSW 80 and IVFFlat 16, but their held-out test Recall@10 fell below 0.95. This is a visible generalization gap, not something hidden by selecting settings on test. For a descriptive, post-hoc threshold check of the predeclared test grid only, the least-p50 test points that reached both 0.95/0.92 were HNSW 320 (test recall 0.9663/0.9742, p50 11.766 ms), IVFFlat 32 (0.9613/0.9633, 137.471 ms), and LMI 64 (0.9800/0.9746, 188.138 ms uncached; 198.958 ms cached). These test-selected points are descriptive and do not replace validation-based selection. At the 0.90/0.88 test threshold, the corresponding settings were HNSW 80, IVFFlat 16, and LMI 16.

HNSW has the lowest measured query latency on this grid, while LMI reached the stricter test target with fewer milliseconds than IVFFlat only at the lower target; at the stricter target, LMI 64 was slower than IVFFlat 32 and much slower than HNSW 320. LMI candidate coverage at 16 probes averaged 0.9225/0.9158 for exact top-10/top-30, with about 66,077 reconstructed candidates (0.65% of the corpus). At 64 probes it averaged 0.9813/0.9750 coverage with about 244,180 reconstructed candidates (2.41%). Candidate coverage means that the exact IDs fell inside the LMI-selected buckets; returned recall additionally requires LMI's scoring and top-k selection to return those IDs. IVFFlat and HNSW candidate-visit counts were not instrumented, so their candidate coverage is not reported.

The cached and uncached LMI modes returned identical ordered IDs for every configuration and measured query. Cache effects on latency were mixed: cached 16 probes had a slightly lower p50 but worse p95/p99; cached 64 probes was slower at all reported quantiles. At higher efforts, the cached median was lower in this single fixed-order run. There were no repeated randomized trials, so this does not support a general speedup claim. The two cache modes remain separate in the measurements and Pareto frontiers.

### Build cost, storage and plans

Each approximate method was built once, serially, over the full table. The heap size was 16,581,132,288 bytes (15.442 GiB) for each method relation; the main table copies are not deduplicated. Main index bytes and builder-process peak RSS were recorded from the database and process telemetry.

| Index | Build time | Index bytes | Index GiB | Builder peak RSS GiB |
|---|---:|---:|---:|---:|
| IVFFlat, 3,162 lists | 3,271.572 s | 16,596,443,136 | 15.457 | 27.321 |
| HNSW, m=16, ef_construction=128 | 14,663.226 s | 20,372,996,096 | 18.974 | 33.453 |
| Native LMI, 3,162 buckets | 16,670.297 s | 16,604,454,912 | 15.464 | 27.324 |

The four separate corpus heaps plus three indexes produced a PostgreSQL database size of 120,162,793,151 bytes (111.910 GiB). LMI's index was 18.5% smaller than HNSW and effectively the same size as IVFFlat (about 0.05% larger), but LMI took about 13.7% longer to build than HNSW and about 5.1 times as long as IVFFlat in this one build each. These figures are single-run observations, not build-time distributions.

The default exact plan was `Limit → Sort → Seq Scan`, on its unindexed exact relation. Default plans for HNSW and every tested IVFFlat setting used `Limit → Index Scan` on `bench_hnsw` and `bench_ivf`. Default LMI plans through 1,024 probes used `bench_lmi`; at 3,162 probes the default planner instead chose `Limit → Sort → Seq Scan`. For every ANN timing, the session locally discouraged sequential scans, and the recorded `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` verified the intended index scan. This measures each ANN access path consistently; the separately recorded default plan shows what PostgreSQL would choose without that setting. In particular, at 3,162 LMI probes, the default planner preferred the sequential scan. That representative full-bucket index plan scored all 10,120,191 postings, had no fallback, and spilled 29,708 temporary blocks read and 29,709 written. Its test p50 was 9,521.756 ms, slower than exact SQL's 4,900.499 ms. Forcing an exhaustive index route is therefore not a query-time win here.

The representative `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` exact plan reported 40,320 shared hits and 1,983,744 shared reads; HNSW at `ef_search=80` reported 2,216 hits and no shared reads; IVFFlat at 16 probes reported 1,816 hits, 9,711 reads and 21.318 ms read time; uncached LMI at 64 probes reported 20,149 hits, 26,007 reads and 50.960 ms read time. These are individual plan samples, not averages over the query panel. Timed query p50/p95/p99 values are separate observations. The job used 12 GB shared buffers and 512 MB `work_mem`; it did not alter global PostgreSQL configuration.

### Correctness and numerical audit

The validator required the full corpus and all input hashes, all 26 expected method/configuration points with 120 results each, separate warm-up/validation/test panels, complete plan evidence, exact SQL results, cache-order identity, native router traces and zero LMI fallbacks. It independently reconstructed routing/candidate information and checked the full-bucket scan. The 3,162-probe LMI trace scored exactly 10,120,191 candidates. The held-out exact SQL ground truth achieved 1.0 self-recall; the Float64 oracle independently rescored the full stored-halfvec corpus. On the test panel exact SQL's mean overlap with Float64 was 0.9975 at top-10 and 0.99917 at top-30. The only exact-vs-oracle set discrepancies were zero-deficit boundary ties, not a changed ground-truth definition.

At all buckets, SQL and native LMI had ordering differences at 13 measured queries and 79 changed positions. Every changed score bit pattern matched exactly; the two top-30 set differences were packed query IDs 82 and 134 (source rows 2021 and 2073) with zero score deficit. These are equal-distance tie permutations. They do not indicate a scoring-contract reversal, and the SQL IDs remain the recall ground truth. Scalar native routing and NumPy/BLAS query-bucket rank order differed for 92 of 120 measured queries, while exact-neighbor bucket assignment mismatches were zero. For the recorded representative route query, native and reconstructed candidate counts matched at most efforts and differed by one candidate at efforts 64 and 128. The high query-rank permutation count is retained as a numerical diagnostic: the raw artifact does not include every alternate BLAS rank list, so it cannot establish that every near-boundary probe set is identical across implementations. The observed recall always measures the actual native route and returned PostgreSQL IDs against exact SQL; it must not be relabeled as a candidate-count proof.

### Resource audit and limitations

PBS recorded `resources_used.mem = 134217728kb` and `resources_used.vmem = 134217728kb`, exactly equal to the 128 GiB request. The job nevertheless completed all stages with exit status 0 and valid artifacts. The separate index-builder RSS peaks were about 27.3 GiB for IVFFlat/LMI and 33.5 GiB for HNSW, substantially below the PBS job-level figure. The archived telemetry does not explain whether the gap came from other job processes, shared memory, filesystem cache, or accounting behavior. Treat the job-level memory record as ceiling-level resource use with no demonstrated RAM headroom; do not extrapolate a smaller RAM request from builder RSS alone. The run finished within the 300 GiB scratch allocation, but peak scratch consumption was not recorded in the archived summary.

The 10M result is a real full-corpus halfvec comparison, not a small-prefix estimate. It provides no full 10M Float32 control, throughput/concurrency study, repeated-build variance, randomized/cold-cache latency distribution or cross-node comparison. There are only 80 test queries and one measured pass per configuration. p99 is consequently sensitive to individual queries, and fixed-order cache/I/O state can affect latency. The 300K Float32 control remains useful but cannot isolate storage-representation effects at 10M.

### Go/no-go

- **Halfvec correctness and provenance: GO.** Full corpus and router pins were verified; exact SQL, independent full-corpus Float64 checks, plans, all-bucket score bits, cache equality, zero fallbacks and artifact hashes passed.
- **Halfvec reproducibility: GO with scope stated.** The complete query-level archive and full Pareto/validation manifest are preserved and checksummed. This is a one-host, one-build, one-query-pass experiment.
- **Halfvec resource feasibility: GO for this allocation only.** The job completed within the 24-hour walltime and 300 GiB scratch request. PBS reported peak memory equal to the 128 GiB allocation, so there is no demonstrated RAM headroom; do not reduce the reservation or extrapolate to Float32.
- **Performance conclusion: GO for reporting, not for a superiority claim.** HNSW led latency; LMI's index was compact and met both held-out targets on the observed test grid, but its query-time/build trade-off depends on recall target. Default-planner and forced full-bucket LMI paths must remain distinct in conclusions.
- **10M Float32 resource gate: NO-GO pending a separate larger-resource plan.** The halfvec job completed within its walltime and scratch request, but the job-level memory accounting exactly reached the 128 GiB request. Reconcile memory accounting and reserve measured headroom before committing a full Float32 run. Do not treat the 300K control as a substitute.
