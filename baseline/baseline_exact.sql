-- PostgreSQL exact vector-search baseline, using only built-in SQL.
-- This is an educational starting point, not a substitute for a pgvector ANN benchmark.
-- Run with psql -X -v ON_ERROR_STOP=1 -f baseline_exact.sql.
-- All data lives in TEMP tables: disconnecting removes it automatically.
-- Run in a fresh session: CREATE TEMP TABLE will fail if these names already
-- exist in the same session. TEMP objects are visible only to this connection;
-- their pages can still occupy temporary storage while the session is alive.
-- This file does not create a persistent research table or an extension.
-- psql -X skips ~/.psqlrc; ON_ERROR_STOP makes SQL errors stop script execution.
-- A psql -f argument is resolved relative to the caller's working directory.
-- \timing is a psql client command, not SQL. It reports elapsed client-side
-- statement time, which is distinct from EXPLAIN's server execution time.
\timing on
-- Establish the server build, selected database and authenticated role.
-- These SELECT/SHOW commands are read-only and provide experiment context.
SELECT version() AS postgres_version, current_database(), current_user;
-- shared_buffers is the server's shared cache allocation, not data read here.
SHOW shared_buffers;
-- work_mem is a per-operation memory limit relevant to sorts and hashes;
-- it is not the total memory budget for this query or PostgreSQL instance.
SHOW work_mem;

-- Generate 10,000 deterministic eight-dimensional vectors. Each coordinate is
-- derived from the row ID and dimension; no random-number seed or external
-- dataset is needed. Values are cast to double precision consistently for
-- both the stored vectors and the query. The generated coordinates are not
-- a realistic embedding distribution, so this is a functional baseline only.
-- PRIMARY KEY enforces unique IDs and creates a B-tree on id. That B-tree does
-- not provide nearest-neighbor order by the computed distance expression.
-- double precision[] is PostgreSQL's variable-length array type, not pgvector.
CREATE TEMP TABLE baseline_vectors (id integer PRIMARY KEY, embedding double precision[] NOT NULL);
-- generate_series(1,10000) emits IDs; the inner series emits dimensions 1..8.
-- For each coordinate, integer arithmetic and modulo 1009 give a reproducible
-- residue; conversion/division gives a double-precision value in [0,1).
-- ORDER BY d fixes coordinate order in ARRAY(...). Modulo can produce duplicate
-- embeddings at different IDs; deterministic does not mean statistically random.
INSERT INTO baseline_vectors (id, embedding)
SELECT id, ARRAY(SELECT ((id * (d * 17 + 11) + d * 97) % 1009)::double precision / 1009.0
                 FROM generate_series(1, 8) AS d ORDER BY d)
FROM generate_series(1, 10000) AS id;
-- Collect statistics on this temporary table for the session's query planner.
-- Autovacuum does not analyze temporary tables, so this explicit step matters.
ANALYZE baseline_vectors;

-- A fixed query vector comes from the same deterministic formula but uses an
-- ID outside the corpus. Array subscripts are one-based in PostgreSQL.
-- This is one fixed query (ID 10001), not a workload sample. The query table
-- has one row, so CROSS JOIN below pairs it with every corpus row.
CREATE TEMP TABLE baseline_query (embedding double precision[] NOT NULL);
INSERT INTO baseline_query
SELECT ARRAY(SELECT ((10001 * (d * 17 + 11) + d * 97) % 1009)::double precision / 1009.0
             FROM generate_series(1, 8) AS d ORDER BY d);
-- Give the planner statistics for the one-row TEMP query table too. Without
-- this, the first run estimated 1,360 rows here and 13.6 million join rows.
-- This changes planning inputs, not the generated vector or distance formula.
ANALYZE baseline_query;

-- Squared Euclidean distance has the same ordering as Euclidean distance and
-- avoids computing a square root for every candidate. The second ORDER BY key
-- ensures reproducible ordering when several rows have identical distances.
-- The LATERAL subquery references each outer (vector, query) pair. It expands
-- dimensions 1..8 and aggregates their squared coordinate differences. The ^
-- operator is exponentiation in PostgreSQL SQL; sum(...) yields float8 here.
-- This is squared L2, not cosine distance. Finite, equal-length arrays are
-- produced by this script; the expression itself does not validate dimensions.
-- CROSS JOIN has no filter. ORDER BY distance, id LIMIT 10 gives exact top-k
-- under this SQL expression; the planner may use a bounded top-N heapsort.
-- EXPLAIN ANALYZE actually executes the query; BUFFERS reveals page activity.
-- Shared/local/temp buffer hits and reads are buffer-manager events, not
-- automatically physical disk I/O: OS cache can satisfy a buffer read.
-- Local buffers are especially relevant for session-local TEMP relations.
-- Check the observed plan before naming nodes or making scan claims.
-- SETTINGS prints nondefault planner-affecting settings, not every GUC.
EXPLAIN (ANALYZE, BUFFERS, SETTINGS)
SELECT v.id, score.distance_squared
FROM baseline_vectors AS v CROSS JOIN baseline_query AS q
CROSS JOIN LATERAL (
  SELECT sum((v.embedding[d] - q.embedding[d]) ^ 2) AS distance_squared
  FROM generate_series(1, 8) AS d
) AS score
ORDER BY score.distance_squared, v.id LIMIT 10;

-- Return the actual neighbors as well as the plan. The plan's timings and
-- psql's timing below are measurements of different scopes; do not conflate
-- them, and do not infer p95 or throughput from this single execution.
-- This second statement runs separately after EXPLAIN and can see warmer
-- caches. The SQL text is repeated to show IDs/distances because EXPLAIN
-- normally reports the plan, not the query's result rows.
SELECT v.id, score.distance_squared
FROM baseline_vectors AS v CROSS JOIN baseline_query AS q
CROSS JOIN LATERAL (
  SELECT sum((v.embedding[d] - q.embedding[d]) ^ 2) AS distance_squared
  FROM generate_series(1, 8) AS d
) AS score
ORDER BY score.distance_squared, v.id LIMIT 10;
