# Baseline 02 — exact pgvector, IVFFlat and HNSW

## Goal and status

This is a small, reproducible first comparison of exact cosine nearest-neighbor search and two pgvector approximate indexes. It is a methodological and educational baseline, not a claim that an algorithm is faster on real CLIP embeddings. Baseline 01 used SQL arrays and squared L2; its timing is not comparable to this experiment. PostgreSQL 18.6 and pgvector 0.8.7 were manually verified by the user. On 2 November 2026 the configured noninteractive connection succeeded and the first 10K run completed. The verified results and limitations are recorded below.

## How to run

From a PowerShell prompt in the project directory:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe baseline\run_baseline_02.py
```

The runner targets `127.0.0.1:5432`, database `learned_indexes_lab`, and user `postgres` unless PGUSER is set. It uses the normal libpq password file or service mechanisms; it does not prompt or save a connection string. Create `%APPDATA%\postgresql\pgpass.conf` privately, using the PostgreSQL password-file syntax `hostname:port:database:username:password`, escape literal colon and backslash with backslashes, and never commit or share the file. An alternative is to provide authentication through an existing local libpq service configuration. Never put passwords into a command line, this repository, output files, or chat. See https://www.postgresql.org/docs/18/libpq-pgpass.html.

Requires a role able to create a schema and tables in this database. pgvector must already be installed in this database. Nothing is installed in the database by the runner. Every invocation generates a unique `b02_...` schema with three persistent tables and two indexes. It does not modify existing tables or indexes and does not delete even its own schema. Record its name and inspect its contents before manually removing it later; an interrupted run can leave a partial schema. A failure writes a `status: failed` JSON with the exception class and completed results; it does not write credentials or exception text. The output folder is ignored by Git. No global settings are changed.

## Dataset, exact truth and reproducibility

`experiments/synthetic_10k.json` specifies seed 20261102, 10,000 vectors, 100 independent held-out queries, 128 dimensions and k=10. NumPy's default RNG draws independent Gaussian float32 coordinates; finite values and nonzero norms are checked. Arrays are generated separately from successive draws of the same seed, with corpus IDs 1–10000 in all three tables. SHA-256 records the canonical contiguous little-endian float32 data and query bytes. Record the NumPy version, since exact RNG or floating-point behavior across library versions/platforms is not promised. The dimension is configurable for a future 768-dimensional experiment, but increasing it or loading CLIP data is a separate study. This isotropic synthetic distribution does not reproduce CLIP's clustering, intrinsic dimension or real-world query distribution.

The three tables have identical values and IDs but distinct physical pages. This ensures that the exact table cannot accidentally use an ANN index, and each approximate table has only its intended ANN index. Exact search is also run before either ANN index is built. Each actual query's separately executed `EXPLAIN (ANALYZE, BUFFERS, SETTINGS, FORMAT JSON)` must show a sequential scan on the exact table or the expected index on the ANN table; unexpected plans abort the run. Plans are saved in full. `EXPLAIN ANALYZE` runs the statement again and adds instrumentation overhead; these are separate from client latency measurements.

`ORDER BY embedding <=> query LIMIT 10` is the indexable cosine query. There is no secondary ID order because that can change indexability. Exact truth uses the ten returned IDs. Duplicate or equal-distance points around rank ten make ID-based recall depend on tie ordering; this synthetic run does not apply tie-aware scoring. Investigate ties before interpreting discrepancies, especially with real or quantized datasets. A float32 cosine result is exact with respect to the stored vectors and pgvector's implemented distance, not infinite-precision mathematics.

## PostgreSQL storage: heap, pages and TIDs

A regular table is stored as a heap relation split into fixed-size pages, commonly 8 KiB; the run records the server's actual `block_size`. A page has a header, line pointers and tuple contents. A tuple identifier (TID, or `ctid`) identifies a page number plus a line-pointer position within a particular relation. It is a physical reference to a row version, not the stable application ID or a Qdrant segment offset. Large values can be stored out of line through TOAST; actual row size and page occupancy should be measured rather than estimated from dimensions alone.

A PostgreSQL index generally returns tuple references. The executor visits the heap as needed and checks whether a version is visible to its transaction snapshot. PostgreSQL's MVCC allows multiple row versions to coexist. UPDATE may create a new row version and index entries; HOT updates are a special case. VACUUM eventually reclaims dead versions and index entries according to the access method and safety rules. TIDs can later be reused. Therefore an experimental learned index must cooperate with snapshots, inserts, deletes, updates, vacuum, concurrency, WAL and recovery; persisting an old ID-to-TID mapping in an external model is not sufficient. This benchmark performs no update, delete, crash or concurrency study.

## Exact cosine search

The cosine distance operator `<=>` orders vectors by `1 - cosine_similarity`. Smaller is nearer; cosine ignores magnitude, and pgvector does not index zero vectors for cosine, so the generator checks for zeros. With no ANN index, the exact query evaluates distance for all visible rows and a top-N sort can retain only the best k as it proceeds. This is exhaustive search even when the `Limit` node returns just ten rows. Exact output is the reference for Recall@10, not evidence of lower latency. SQL and index plan behavior are specified in the pgvector documentation: https://github.com/pgvector/pgvector/tree/v0.8.7.

## IVFFlat

IVFFlat learns centroids during index construction and assigns data vectors to lists. At query time it selects the `ivfflat.probes` closest lists and evaluates candidates from those lists. A neighbor assigned to an unsearched list cannot be returned. More probes generally improves coverage at extra work, but exact recall and runtime are empirical and not guaranteed monotonic on all conditions. Training needs representative, already loaded data; this script creates the index after COPY and ANALYZE. Lists=100 and probes 1, 5, 10 are small exploratory settings, not tuned defaults. pgvector's cosine operator class is `vector_cosine_ops`.

## HNSW

HNSW builds a hierarchical graph with sparse higher layers for navigation and a denser lower layer. A query starts at an entry point, navigates toward nearby nodes, and searches candidate neighborhoods; it does not exhaustively inspect the corpus. `m` controls graph connectivity, `ef_construction` affects construction search breadth, and `hnsw.ef_search` controls query search breadth. Search can miss true neighbors; graph quality, build order, data distribution and settings matter. Larger search breadth usually costs more and may improve recall, but must be measured. This baseline uses m=16, ef_construction=64 and ef_search values 10, 40, 100. Exact graph construction reproducibility is not guaranteed merely by the dataset seed.

## Planner, executor and experimental controls

The planner estimates costs and chooses among sequential scan, index scan and other operations using relation statistics, operators, costs and settings. An index existing does not prove it is selected. The executor runs the selected plan, obtains candidate TIDs, checks visibility and computes or rechecks expressions as required. For a small table the planner can prefer a sequential scan even when an ANN index exists. For ANN experiments this framework uses transaction-local `enable_seqscan=off` to encourage the intended path, then asserts the actual JSON plan contains the expected index for every query. This is an explicitly forced experimental comparison, not a claim about PostgreSQL's default planner choice. `SET LOCAL`/`set_config(..., true)` confines each setting to the transaction, and separate tables avoid competing ANN indexes. Iterative scans are off; filtering is not studied.

Every configuration warms up on the first ten query vectors, then times all 100. Per-query client wall time uses a monotonic clock around execute plus fetching results, and includes driver and local connection overhead. Each timed query is followed by a separate instrumented EXPLAIN query, so cache warmth and instrumentation may influence subsequent timings. Runs happen in fixed order (exact, IVFFlat sweep, HNSW sweep), are single-client and not randomized. No cold-cache, concurrency, throughput, tail significance or cross-machine claim follows from these numbers. p50 and p95 are NumPy interpolated percentiles over 100 observations, not confidence intervals. Separate EXPLAIN planning and execution times have different scope from client time; buffer counts show PostgreSQL buffer operations, not necessarily physical disk reads.

Recall@10 is `|exact IDs ∩ retrieved IDs| / 10`, with missing rows counting as misses. Each JSON entry records IDs, distances, query ID, latency, recall, and complete plan; each configuration has p50/p95 and mean recall. Build duration is client wall time for CREATE INDEX plus commit; `pg_relation_size` gives index bytes, not table size, training memory, WAL or total disk usage. Both indexes are built once on independent physical copies, and system cache, OS scheduling, server activity, dataset randomness and small sample sizes can dominate. No claim of a statistically significant winner should be made without repeated independent runs and matched-recall comparisons.

## Tests and next stage

`unittest` checks deterministic generation, nonzero data, dimensions, recall, configuration bounds, and plan guards without needing a server. A successful database run is a separate integration test; inspect the saved JSON status and all plan nodes. Future work should add real held-out embeddings, independently verified ground truth, repeated randomized trials, update/filter behavior and controlled resources. Integrate learned routing only after specifying safe TID, MVCC, storage and recovery semantics. Do not infer a PostgreSQL speedup from previous Qdrant results.

Further reading: [PostgreSQL index access methods](https://www.postgresql.org/docs/18/indexam.html), [EXPLAIN](https://www.postgresql.org/docs/18/sql-explain.html), [MVCC](https://www.postgresql.org/docs/18/mvcc-intro.html), and [pgvector](https://github.com/pgvector/pgvector/tree/v0.8.7).

## Observed run — 2 November 2026

Run `b02_20261102_125029_53499e96` completed on Windows x64, PostgreSQL 18.6, pgvector 0.8.7, Python 3.13.15, NumPy 2.5.4, Psycopg 3.3.6 and pgvector Python 0.5.1. Server block size was 8192 bytes, shared_buffers 128 MB and work_mem 4 MB. The experiment used 10,000 rows, 128 dimensions, 100 held-out queries, k=10, seed 20261102 and ten warmup queries per configuration. All three tables had identical 10,000 IDs and vector values by SQL full-join comparison. The corpus float32 SHA-256 was `25f39c19370c262a63157bf460194d18993691955ccbe88c63cbbba17e9a39d6`; query hash was `0c0e88040cfeef60344c30f26d3db25b03d288b94aaee963b970d7adf4151a9d`.

| Method | Parameter | Mean Recall@10 | Client p50 ms | Client p95 ms | EXPLAIN execution p50 ms | EXPLAIN execution p95 ms |
|---|---:|---:|---:|---:|---:|---:|
| Exact | — | ground truth | 6.20455 | 8.71771 | 6.5645 | 8.0672 |
| IVFFlat | probes=1 | 0.058 | 0.53230 | 0.99263 | 0.0775 | 0.1261 |
| IVFFlat | probes=5 | 0.212 | 0.88385 | 1.63964 | 0.2485 | 0.3909 |
| IVFFlat | probes=10 | 0.326 | 1.19105 | 2.17094 | 0.5465 | 0.8406 |
| HNSW | ef_search=10 | 0.258 | 0.97080 | 1.45750 | 0.3340 | 0.6505 |
| HNSW | ef_search=40 | 0.564 | 1.95015 | 2.35140 | 0.9920 | 1.4141 |
| HNSW | ef_search=100 | 0.833 | 3.00930 | 3.83661 | 1.8865 | 2.7550 |

IVFFlat build took 1013.2471 ms including commit and its index size was 5,914,624 bytes; HNSW took 6583.3829 ms and 8,339,456 bytes. These are one build each. Increasing each query budget improved measured mean recall in this run, while median latency also rose. Approximate queries were faster than exhaustive search here, but their measured recall was below one; these are not matched-recall comparisons, and a 10K isotropic synthetic corpus does not establish performance on CLIP data.

All 100 exact plans were `Limit → Sort → Seq Scan`; all 300 IVFFlat plans were `Limit → Index Scan` on `ivf_cosine`, and all 300 HNSW plans were `Limit → Index Scan` on `hnsw_cosine`. The ANN experiments used transaction-local `enable_seqscan=off`; the plans do not establish default planner choices. Every query returned ten unique IDs. A separate NumPy float64 cosine calculation on the generated float32 vectors matched the exact pgvector ordered top 10 for all 100 queries. The audit independently recomputed each reported recall value. Machine-readable per-query results, full JSON plans and metadata are in `results/b02_20261102_125029_53499e96.json`; verification is in the adjacent `_verification.json` file. The results directory is Git-ignored. The successful schema remains in the research database for inspection; nothing was deleted.

During initial attempts Psycopg reported that text COPY could not adapt a NumPy array. Explicit pgvector `Vector` wrapping alone did not suffice because the cursor had been opened before adapters were registered. Opening a new cursor after registration and wrapping COPY vectors fixed the integration. Failed attempts are retained as failed JSON status records, not measurements. The successful run and separate validation confirmed the corrected path; four offline tests also passed. The saved results include execution plans for separately repeated EXPLAIN statements, not the timed statements themselves. Prepared statements were disabled, and both queries used the same SQL and transaction-local settings. The benchmark remains an exploratory, single-client, fixed-order, warm-cache-influenced run with no confidence intervals or realistic workload claims.
