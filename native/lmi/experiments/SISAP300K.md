# Native static LMI on SISAP23 300K

## Input and retrieval contract

This comparison uses the complete 300,000-row SISAP23 LAION CLIP corpus at 768 dimensions. Each relation uses the source row's one-based ID. The separate public query file supplies zero-based source rows 20–39 for warm-up, 1000–1039 for validation and 2000–2079 for test. The manifest records the exact rows, binary COPY digests and source HDF5 digests. The PostgreSQL ground truth exhaustively ranks the complete corpus with `<=>` for each precision. An independent blocked Float64 NumPy oracle reads the original corpus and queries and applies each storage conversion before exhaustively ranking all 300,000 rows. ANN recall uses exact PostgreSQL result IDs. The comparison to the Float64 oracle is reported separately. Equal SQL distances can have arbitrary result order.

The primary representation is `halfvec(768)`, consistent with the accepted Qdrant Float16 storage. The `vector(768)` control widens the available source coordinates to Float32. Widening a Float16 source does not recover any precision lost upstream. Comparing per-storage oracle rankings isolates representation from approximate routing, and comparing indexed recall to the exact ranking of the same representation measures search error. The corrected LMI stores raw scoring values and keeps normalized values for routing. The original 10K scoring discrepancy is documented in [STATIC_LMI.md](../STATIC_LMI.md).

The frozen 768→512→548 router comes from the earlier Qdrant v3/router_format=1, cosine-normalized 300K configuration. The source is mainline `9b12d583b1bf9df802b2cc420244bd3c24732d86`. The model was trained on a sample of 32,768 corpus points for 30 epochs using seed 42. PostgreSQL builds its own assignments and postings with the pinned weights. The independent validation and test *queries* are disjoint, while the frozen training sample is drawn from the indexed corpus. This measures the existing in-domain configuration.

## Measurement

The tests run in a disposable PostgreSQL 18.6 cluster using pgvector 0.8.7 at `f37c13f68b57d2c3472b2214fbcff699d6d34876` with the native scoring code at `9e587865dfef346c0a8dd3dc673ec8bad4dbb81f`. The host exposes 16 logical CPUs (Intel Core Ultra 9 285H) and 23 GiB of RAM to Ubuntu 26.04 on WSL. The benchmark uses Linux scratch storage, one backend for measurements, 1 GiB shared buffers, 1.5 GiB maintenance work memory, 96 MiB query work memory, JIT disabled and I/O timing enabled. It builds the methods serially. An initial parallel halfvec IVFFlat build worker exited with signal 11. The serial retry builds IVFFlat, HNSW and LMI with zero maintenance workers. The cause of the parallel crash remains unresolved, including whether it reproduces under unmodified pgvector.

IVFFlat uses 548 lists with probes 4/16/32/64/128. HNSW uses m=16 and ef_construction=128 with ef_search 40/80/160/320. LMI probes 8/16/32/64/128/548 and tests model caching off and on as separate series on the same index. Each point takes 20 untimed warm-ups before timing the 40 validation and 80 test queries. ANN points encourage the named index through a local planner setting. The default plan, actual timed statement shape and a separate `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` are recorded for representative query 21. Exact uses a dedicated corpus with no ANN indexes. Latency is server-side wall time including statement planning, executor work and result aggregation. It excludes client transport, insert of the result record, and the separate plan and router probes.

Coverage is the fraction of exact IDs assigned to a probed LMI bucket. It uses the native scalar logits and normalization for every exact neighbor and every measured query. The validator independently reconstructs full-corpus candidate counts with NumPy and compares them with actual AM traces for query 21. It also checks predictions against returned IDs. IVFFlat and HNSW do not report visited candidate coverage with this instrumentation. Recall@10 uses the first ten results from the same top-30 query.

The report retains the p50/Recall@10/Recall@30 Pareto frontier within and across methods. At joint targets of (0.90, 0.88) and (0.95, 0.92), it selects the lowest validation p50 among qualifying points and reports that fixed point on the test panel. A test-panel frontier is descriptive. The CPU and I/O observations come from one fixed-order warmed run per precision on one host. PostgreSQL buffer reads can be satisfied by the WSL page cache. The representative plan's block counts and timing are measurements of one query at each point. Backend VmHWM includes mapped shared buffers, and it measures the serial builder process. It is not total host memory or steady-state query memory. The database-size field includes separate physical copies of the corpus for the four methods. p99 on 80 test queries is sensitive to individual slow queries.

## Reproduction

Use the native regression harness to build the pinned runtime. Set NATIVE_RUNTIME to the root subdirectory of the scratch path printed by the harness. Use Python 3.11 or newer with NumPy and h5py and point the variables at the authoritative frozen router directory and SISAP23 HDF5 files. The run and validation outputs belong outside Git.

```bash
bash native/lmi/tests/run_wsl.sh --learned --corruption

EXPERIMENTS=native/lmi/experiments
python "$EXPERIMENTS/sisap300k_prepare.py" "$ROUTER" "$CORPUS" "$QUERIES" "$RUN_INPUT"
bash "$EXPERIMENTS/run_sisap300k.sh" "$NATIVE_RUNTIME" "$RUN_INPUT" halfvec vector
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 python "$EXPERIMENTS/sisap300k_validate.py" \
    "$CORPUS" "$QUERIES" "$ROUTER" "$RUN_INPUT" "$COMPACT_MANIFEST"
```

The raw output includes observations with IDs and individual latencies, native router ranks and exact-neighbor buckets, full plans, build measurements, environment and the trace log. The validator does not connect to PostgreSQL.


## Primary halfvec result

Validation selected these points for the joint Recall@10/30 target of 0.95/0.92. The table reports their held-out test results.

| Method | Effort | Recall@10 | Recall@30 | p50 ms | p95 ms | p99 ms |
|---|---:|---:|---:|---:|---:|---:|
| Exact SQL | exhaustive | 1.0000 | 1.0000 | 218.587 | 263.345 | 269.756 |
| HNSW | ef_search 40 | 0.9700 | 0.9392 | 3.067 | 5.723 | 8.823 |
| IVFFlat | 16 probes | 0.9600 | 0.9363 | 9.612 | 17.281 | 19.691 |
| LMI, cache off | 32 probes | 0.9650 | 0.9508 | 15.373 | 18.806 | 19.996 |
| LMI, cache on | 32 probes | 0.9650 | 0.9508 | 13.321 | 18.608 | 20.527 |

At the lower 0.90/0.88 validation target, LMI selected 16 probes and achieved test recall 0.9338/0.9150 in 9.633 ms with the cache off and 7.992 ms with it on. HNSW and IVFFlat selected the same configurations shown above. HNSW was fastest at both targets. The validation frontier across methods contained the four HNSW points and exact. Some high-recall LMI and IVFFlat points remained on the descriptive test frontier.

| Index | Build s | Main index bytes | Builder peak RSS KiB |
|---|---:|---:|---:|
| IVFFlat | 49.023 | 494,215,168 | 1,264,072 |
| HNSW | 453.763 | 611,065,856 | 1,515,520 |
| LMI | 97.196 | 496,926,720 | 971,220 |

Each corpus heap was 491,782,144 bytes plus 8,192 bytes of TOAST storage. The combined experimental database was 3,589,543,615 bytes.

Exact used `Limit → Sort → Seq Scan`. Measured ANN plans used `Limit → Index Scan` on the intended index in all points and were also verified under the timed wrapper. The default planner chose the named index for ANN settings up to LMI 128. It chose a sequential scan with sort at LMI 548, so all-bucket timing is an explicitly encouraged index-plan measurement. The trace scored all 300,000 postings with zero fallbacks at that point.

LMI with every bucket recovered the same order on 117 of 120 measured queries and the same top-30 set on 118. The two set differences (queries 74 and 109) and one order-only difference (134) had bit-identical SQL distances at every changed position. SQL exact versus the independent Float64 oracle had the same two set disagreements, with cosine deficits at or below 2.23 × 10⁻¹⁶. The reported ID recall is unchanged by this diagnosis. At 548 probes, mean test candidate coverage was 1.0 and strict ID Recall@30 was 0.9933 because of those ties.

At 32 probes, mean test LMI coverage was 0.9650/0.9575 and mean reconstructed work was 21,382 postings. There were no scalar-versus-NumPy bucket assignment disagreements among the exact IDs, and 6 of 120 complete query bucket orders differed. No recorded LMI result fell outside the NumPy-reconstructed candidate buckets. At query 21, exact read 19,712 shared blocks and hit 40,320. HNSW at 40 used 1,020 hits and IVFFlat at 16 used 2,620 hits with no shared reads in those samples. LMI at 32 recorded 5,024 hits with cache off and 4,693 with cache on, also with no reads. The two cache modes returned identical ordered IDs across the whole sweep. Cache-on p50 was lower at 8–64 probes and higher at 128 and 548 in this fixed-order run. The measured block reduction and observed latency are separate evidence.

## Float32 control and error attribution

| Method at 0.95/0.92 validation target | Effort | Test Recall@10 | Test Recall@30 | p50 ms | p95 ms | p99 ms |
|---|---:|---:|---:|---:|---:|---:|
| Exact SQL | exhaustive | 1.0000 | 1.0000 | 1,138.028 | 1,338.751 | 1,433.899 |
| HNSW | ef_search 80 | 0.9825 | 0.9692 | 5.373 | 11.293 | 13.032 |
| IVFFlat | 16 probes | 0.9675 | 0.9433 | 25.187 | 36.033 | 42.961 |
| LMI, cache off | 32 probes | 0.9650 | 0.9488 | 41.409 | 57.450 | 62.731 |
| LMI, cache on | 32 probes | 0.9650 | 0.9488 | 36.180 | 54.103 | 61.766 |

At the lower target, Float32 LMI selected 16 probes. Test recall was 0.9338/0.9142 with p50 of 27.148 ms uncached and 20.380 ms cached. Both cache modes returned identical ordered IDs throughout the Float32 sweep. The named paths and default-plan behavior matched the halfvec track. The representative Float32 exact plan hit 1,050,000 blocks and read 151,968, with 416.638 ms attributed to shared reads. At LMI 32, cache off recorded 10,751 hits and 1,357 reads and cache on recorded 10,964 hits and 813 reads. These samples also reflect the fixed run order and warmed storage state.

| Float32 index | Build s | Main index bytes | Builder peak RSS KiB |
|---|---:|---:|---:|
| IVFFlat | 148.342 | 1,232,158,720 | 2,018,600 |
| HNSW | 947.833 | 1,222,017,024 | 2,191,932 |
| LMI | 134.855 | 1,234,911,232 | 2,023,784 |

Each Float32 corpus table used a 15,728,640-byte main heap and 1,242,660,864 bytes of TOAST storage. Total database size was 8,743,122,623 bytes.

The independent exhaustive Float64 oracle returned identical top-10 and top-30 sets across representations for all 120 validation and test queries. This is limited to the measured panels. The corpus is already Float16, while the query source is Float32. The SQL exact tracks had a mean test top-30 overlap of 0.99917, with the differences confined to cutoff tie queries 74 and 109. Within the Float32 track, all-bucket LMI again matched exact SQL on 118 top-30 sets and 117 ordered lists. Every changed position was a bit-identical SQL tie, including the order-only change at query 49. The two exact SQL versus independent Float64 set differences were at machine-epsilon-scale deficits. On this input, the observed recall loss at selective settings is associated with approximate search and tie selection. The independent representation comparison showed no top-30 membership loss.

Full p50/Recall@10/Recall@30 frontiers, both targets, full quantile series, SQL score-bit evidence, plan summaries, input hashes, index definitions, and artifact hashes are in [verified_sisap300k.json](verified_sisap300k.json). Untracked query-level evidence and full plans are archived under `results/sisap300k/2026-11-19-sisap23-300k-wsl-serial`. The archive includes the failed parallel build's server log and the four-query 10K score replay. Corpus, router weights and PostgreSQL cluster files stay outside the archive and Git.

HNSW delivered the lowest observed latency at both recall targets in both tracks. The halfvec LMI index was about 19% smaller and built in about one fifth the time of HNSW, with higher query latency at the matched target. These measurements support a storage/build/query trade-off on this fixed grid. They provide no throughput or multi-host evidence. IVFFlat and HNSW used one construction per precision, so repeat-build variation remains unmeasured.
