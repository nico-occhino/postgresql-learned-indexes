# Baseline 01 — exact search with built-in PostgreSQL SQL

## Evidence and status

The values below are from **one first execution**, as supplied by the user. The complete raw `psql` transcript is not stored in this project, so details absent from the supplied results (including nearest-neighbor IDs and per-node startup times) remain unrecorded. This run preceded the later addition of `ANALYZE baseline_query`; the plan described here is the original, unanalyzed-query-table plan. No benchmark was rerun for this update.

| Observation | Verified first-run value |
| --- | --- |
| Platform, server, database | Windows x86_64; PostgreSQL 18.6; `learned_indexes_lab` |
| Corpus and query | 10,000 vectors; 8 dimensions; squared Euclidean distance; k=10; temporary `double precision[]` tables |
| `shared_buffers`, `work_mem` | 128 MB; 4 MB |
| Initial 10,000-row INSERT | 40.259 ms (`psql` statement timing) |
| `ANALYZE baseline_vectors` | 23.540 ms (`psql` statement timing) |
| Planning / execution time | 0.394 ms / 30.969 ms (`EXPLAIN ANALYZE`) |
| `Limit` | 10 result rows |
| `Sort` | top-N heapsort, 25 kB memory |
| `Nested Loop` | estimated 13,600,000 rows; actual 10,000 rows; completion about 30.348 ms |
| Vector-table `Seq Scan` | estimated 10,000; actual 10,000; approximately 0.540 ms; local hit=154 |
| Query-table `Seq Scan` | estimated 1,360; actual 1 per invocation; loops=10,000; local hit=10,000 |
| `Aggregate`; `generate_series` | aggregate loops=10,000; function emitted 8 dimensions per invocation, loops=10,000 |
| Execution buffers | shared hit=3; local hit=10,154; no execution buffer reads reported |
| Planning buffers | shared hit=81; local hit=1 |
| Returned neighbor IDs/distances, per-node startup times, other per-statement times | Not supplied; no values inferred |

The SQL script is a deterministic functional demonstration. It performs a full exact ranking using PostgreSQL arrays and arithmetic. It contains no pgvector `vector` column or approximate index.

## Statement-by-statement walkthrough

1. `\timing on` is a **psql meta-command**, interpreted by the client. It prints wall-clock elapsed time for each statement from the client's perspective. It is not a PostgreSQL SQL statement. Client timing includes more than the executor's measured time, including communication and result handling.
2. `SELECT version(), current_database(), current_user` identifies the server build, connection target, and authenticated role. It is read-only. `SHOW shared_buffers` reports the configured capacity of the shared buffer cache. `SHOW work_mem` reports a per-sort or per-hash operation memory limit; multiple operations or sessions may each use it. Neither setting is a measured resource use for this query.
3. `CREATE TEMP TABLE baseline_vectors (id integer PRIMARY KEY, embedding double precision[] NOT NULL)` creates a session-local corpus. `PRIMARY KEY` makes `id` unique and implicitly creates a B-tree index on `id`. It does not index distance. `NOT NULL` excludes a null array but does not, by itself, enforce eight non-null coordinates or a fixed array length. The generated data supplies those properties.
4. `INSERT ... SELECT ... FROM generate_series(1, 10000)` makes 10,000 candidate IDs. An inner `generate_series(1, 8)` supplies dimension numbers. `ARRAY(SELECT ... ORDER BY d)` fixes element order. For ID *i* and dimension *d*, the coordinate is `((i * (d * 17 + 11) + d * 97) % 1009)::double precision / 1009.0`. For the positive generated IDs, the integer remainder is 0–1008, so each coordinate lies in `[0, 1)`. The arithmetic is deterministic and needs no random seed or download. Modulo 1009 can repeat patterns: distinct IDs may have identical embeddings. This corpus is not a model of real embedding distributions.
5. `ANALYZE baseline_vectors` samples the table and stores statistics used for cardinality and cost estimates. The owning session must analyze a temporary table explicitly because autovacuum cannot analyze another session's temporary table. Statistics inform planning; they do not change data or guarantee accurate estimates for every expression.
6. `CREATE TEMP TABLE baseline_query ...` and its `INSERT` create one eight-coordinate query with the same formula using ID 10001, outside the candidate ID range. In the first run this table was **not analyzed**, and the planner estimated 1,360 rows where there was one. The revised script now runs `ANALYZE baseline_query` immediately after insertion. That updates statistics for future plans without changing the row or distance expression; the revised plan has not been measured.
7. `EXPLAIN (ANALYZE, BUFFERS, SETTINGS)` plans **and executes** the search. `ANALYZE` records observed rows, loops and timing; `BUFFERS` reports buffer-manager activity; `SETTINGS` lists nondefault settings relevant to planning. `EXPLAIN` itself reports a plan instead of the top-10 rows. Planning time and execution time have different scopes.
8. The final `SELECT` repeats the search to display the actual neighbors. It is a separate execution. Its cache state can differ after `EXPLAIN`; its `psql` timing should not be equated with the plan's execution time.

## The distance and ranking query

`FROM baseline_vectors AS v CROSS JOIN baseline_query AS q` pairs every corpus row with the sole query row. With the intended 10,000 and one rows, that yields 10,000 pairs before scoring. `CROSS JOIN LATERAL (...) AS score` lets the inner expression refer to the current `v` and `q` rows. `generate_series(1, 8)` iterates dimensions, and PostgreSQL arrays use one-based subscripts. The expression is:

```text
distance_squared(v, q) = Σ[d=1..8] (v.embedding[d] - q.embedding[d])²
```

PostgreSQL's `^` is exponentiation. The expression computes squared Euclidean (L2) distance with floating-point arithmetic. Since square root is monotone for nonnegative values, squared L2 gives the same nearest-neighbor order as L2 for these finite vectors without computing a square root for each candidate. This is not cosine similarity. Floating-point sums can exhibit rounding; SQL `ORDER BY score.distance_squared, v.id` gives an explicit ID tie breaker when computed distances compare equal. `LIMIT 10` returns ten rows only after ranking the candidates. A bounded top-N sort can reduce sort memory, but it cannot skip distance evaluation for the unseen rows unless a suitable access path exists. The `id` B-tree is not ordered by query-dependent distance.

This is an *exact result relative to this expression and corpus*: all candidate rows must be considered. It does not imply exact mathematical real-number distance or guarantee meaningful nearest neighbors for real embeddings.

## First-run execution plan, node by node

Read an `EXPLAIN` tree from its indented leaves toward the parent. The supplied first-run observations establish the following nodes and figures; the complete raw tree and any additional nodes were not supplied, so their order and timings are not reconstructed here.

1. **`Seq Scan on baseline_vectors`:** PostgreSQL visited the 10,000 candidate rows. Estimate and actual count both equaled 10,000. The reported time was approximately 0.540 ms and the node recorded 154 local buffer hits. The ID primary-key B-tree cannot order rows by the query-dependent distance. This scan time alone is a small part of the whole query; it excludes repeated scoring and sorting above it.
2. **`Seq Scan on baseline_query`:** The query table contained one row. The scan reported one actual row per invocation and 10,000 loops, yielding 10,000 row visits across invocations and 10,000 local buffer hits. Its estimate of 1,360 rows was 1,360 times the actual one-row cardinality. The likely cause is that this newly created temporary table had not been analyzed; PostgreSQL had no collected table statistics for it. The amended script analyzes it, but no post-change plan is claimed.
3. **`Function Scan on generate_series`:** For each vector/query pair, it emitted eight dimension numbers. With 10,000 loops, that is 80,000 dimension emissions in this run. These are dimension iterations, not 80,000 corpus rows.
4. **`Aggregate`:** It summed eight squared coordinate differences for each pair. It ran 10,000 times, producing one squared-distance value per candidate pair. Repeated function and aggregate work helps explain why the vector scan's roughly 0.540 ms does not represent the full search cost.
5. **`Nested Loop`:** It produced 10,000 candidate/query pairs and finished at about 30.348 ms. The planner estimated 13,600,000 rows: 10,000 estimated vectors multiplied by 1,360 estimated query rows. The actual product was 10,000 × 1. Thus the join estimate was also 1,360 times too high. This is cardinality-estimate propagation, not evidence that millions of rows were executed.
6. **`Sort`:** It ordered scored candidates by squared distance and then ID. The observed method was **top-N heapsort**, using 25 kB of sort memory. With `LIMIT 10`, PostgreSQL could retain a small set of best candidates while still evaluating the input rows. The 25 kB is the sort's reported memory, not total backend RAM or `work_mem` consumption across the server.
7. **`Limit`:** It returned ten rows. It does not make this exact search a ten-row scan: the scores of the candidate rows still have to be considered. The returned IDs and distances were not provided, so they are not listed here.

`actual time=a..b rows=r loops=l` is measured per invocation: `rows` is the average emitted rows **per loop**, so `rows × loops` approximates total emitted rows. Startup and completion times for individual nodes were not supplied except the approximate completion figures above. Node times are **inclusive of child work**, so adding the nested-loop, scan, aggregate and sort times would double-count work. `cost=x..y rows=n width=w` is a planner estimate in abstract cost units; cost values are **not milliseconds**. The first run reported 0.394 ms planning time and 30.969 ms execution time. Execution time excludes the earlier INSERT and ANALYZE and the later result-returning SELECT.

The 1,360× join-row error is an instructive planner example. A sound estimate for the analyzed corpus did not compensate for missing statistics on the one-row temporary query table. Estimates influence plan choice, even though they do not change the SQL result. The newly added `ANALYZE baseline_query` is expected to give the planner better cardinality information, but the size and effect of any new estimate require a new observed plan and are deliberately not asserted.

## Buffers versus physical I/O

PostgreSQL pages are normally 8 KiB in a default build, but check `SHOW block_size` before converting counts to bytes for a particular server. A buffer **hit** means the page was already in a PostgreSQL buffer pool. A buffer **read** means PostgreSQL brought a page into that pool; the operating system's filesystem cache may satisfy it without physical storage I/O. Buffer `dirtied` means a page became modified in memory, and `written` means a page was written by the backend during the measured operation. These counters are events, not unique-page counts or an exact disk-byte meter. Timing and disk-read claims require appropriate I/O instrumentation and cache controls.

In the first run, **execution** reported shared hit=3 and local hit=10,154, with no execution buffer reads reported. The 10,154 local hits match the reported 154 on the corpus scan plus 10,000 on repeated query-table scans; this is an accounting observation, not 10,154 distinct pages. **Planning** separately reported shared hit=81 and local hit=1. Do not add planning and execution counters to claim query-executor I/O. Hits show cache accesses, **not physical disk reads**; absence of reported execution reads does not establish that the entire workflow (table creation and insertion included) performed no disk I/O.

`shared` buffers are PostgreSQL's shared pool for ordinary relations and indexes. `local` buffers serve temporary relations owned by the current session, so local hits/reads are especially pertinent here. `temp` buffers in an `EXPLAIN` report refer to temporary files used by operations such as sorts that spill to disk; they are distinct from the local buffers of `CREATE TEMP TABLE` relations. A sort staying within memory need not show temp-file blocks. `shared_buffers` is configured capacity, not the number of shared hits; `work_mem` is a limit, not measured sort usage.

## Temporary and persistent table lifecycle

`CREATE TEMP TABLE` creates a relation visible only in the current PostgreSQL session. Its schema object and rows disappear when the session ends (the default `ON COMMIT PRESERVE ROWS` keeps rows across commits within that session). Another connection to `learned_indexes_lab` cannot query these tables. Re-running the script in the **same** session will fail at the first `CREATE TEMP TABLE` unless the tables are dropped; running `psql -f` in a fresh connection avoids that collision. Temporary tables can consume memory and temporary disk space while alive and are not equivalent to an in-memory-only table.

A regular `CREATE TABLE` creates persistent catalog objects and stored data visible to authorized sessions and retained across disconnects and server restarts. A later pgvector benchmark with persistent tables will have different durability, visibility, maintenance and cache behavior. Neither this script nor its temporary tables create a durable, reusable dataset.

## Benchmark limitations and interview takeaways

- One fixed query and a small synthetic corpus cannot estimate p50/p95/p99 latency, throughput, recall, scaling, or behavior on real embeddings. There is no repeated-run or cold/warm-cache protocol.
- The query uses `double precision[]` plus SQL `generate_series` and `sum`, not pgvector's storage format or native distance kernels. Its timings must not be used as a fair pgvector, IVFFlat, HNSW or learned-index comparison.
- The same SQL runs twice. The second run may benefit from cache warming, and the two timing instruments measure different scopes.
- Array length and element validity are implied by this generator, not constrained by the schema. Null, mismatched, non-finite, and other edge cases are not tested.
- `ANALYZE` improves estimates; it does not force a plan. A sequential scan is a valid baseline when every row needs a query-dependent score. The primary-key B-tree solves ID lookup and uniqueness, not nearest-neighbor ordering.
- `EXPLAIN ANALYZE` executes the query. In engineering interviews, distinguish estimated cost from observed time, per-loop rows from total work, buffer reads from device I/O, and temporary table lifetime from transaction lifetime.

## Provenance and remaining evidence

The measured values in this document come from the user's verified summary of a **single** PostgreSQL 18.6 execution. The raw `psql` transcript, run timestamp, complete plan indentation, and neighbor result rows were not provided. They would be useful for an archival thesis record but are not inferred here. The SQL script was subsequently amended only to analyze the one-row query table. No measurements in this document describe the amended script.
