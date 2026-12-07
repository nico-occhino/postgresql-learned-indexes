# Task 4.3 accounted shard-query prototype

4 December 2026. **Experimental; local correctness fixtures only.** `task43_shard_query.py` prepares session-local SQL functions on a dedicated, idle autocommit connection. Each request opens its own transaction, applies transaction-local scan settings, resets the explicit executor counter, executes an ordered search, obtains one scan notice and executor count, and returns a shard response containing their sum, the separate components, result IDs/distances, server-side elapsed time and client elapsed time. It rejects missing or multiple traces, zero index work, DLI fallbacks, unexpected executor count and invalid configuration. A separate EXPLAIN ANALYZE audit checks a named index; the audit performs work and must not be confused with the request.

The HNSW counter counts index support-function calls, the IVFFlat counter counts posting-distance calls excluding centroid routing, and the DLI trace counts its native candidate scores. The explicit executor wrapper counts the result projections. Their sum is meaningful only for this exact query path; the counts include executor projection calls that an engine may avoid. Preserve both components and the omitted routing costs when comparing work across engines. This is not a universal SQL work counter. The wrapper is VOLATILE/PARALLEL UNSAFE, and its overhead and planner consequences are not yet quantified; timings are fixture evidence only.

## Local checks

On a disposable PostgreSQL 18 instance, separate fresh databases tested the same request for HNSW, IVFFlat and buffer-only temporal DLI. Each used a named ANN plan, returned 30 results on repeated requests, reported positive index work plus exactly 30 executor calls, recorded positive server/client time, and restored the trace GUC after the transaction. A non-autocommit connection was rejected. The DLI fixture has no trained or published model.

A separate local 400-row fixture used two fresh PostgreSQL instances with hash-assigned shards. The coordinator fanned out concurrent accounted HNSW requests, and its merged top-30 matched the two forced sequential exact shard results. It verified positive per-shard server times, summed work and transaction-local setting restoration. Both instances were stopped. This is a local in-process client over two local servers, not a networked PBS gate or a production-scale experiment.

## Remaining gates

The query function is installed only in the backend's temporary schema. The caller must own one connection per in-flight request, verify the live ID set and the actual index path, reject NULL vectors and unaccounted scans, and separately validate rank-30 ties and full global exact gold. A separate plan audit does not prove that every later PL/pgSQL execution uses that plan: stronger actual-plan evidence is needed. Filtered requests, trained DLI-best generations, multi-node startup, failure handling, executor-counter security review, timing overhead, and concurrency/maintenance tests remain open. No primary or rehearsal PBS jobs have been submitted.

Tests `tests.test_task43_shard_query_integration` (set `TASK43_TEST_METHOD` to hnsw, ivfflat or dli) and `tests.test_task43_two_accounted` require fresh disposable PostgreSQL databases using the combined research library and standalone executor-counter module. They create extensions, tables and indexes.

## Accounted coordinator entry point

The experimental `task43_coordinator.coordinate` entry point now accepts one distinct dedicated connection per shard, runs requests concurrently, merges by cosine distance and ID, and retains per-shard index counts, explicit executor counts, shard server times, shard client times and end-to-end client time. It fails on reused connections, missing shards or inconsistent work sums. Two pure known-answer tests passed. A repeated two-instance HNSW fixture used this entry point and matched the independent sequential top-30, with 30 explicit result-projection evaluations per shard and positive per-shard times. This does not resolve the filtered HNSW/IVFFlat rank-30 inversion documented in [the filtered fixture finding](../fpg/TASK43_FILTERED_FIXTURE_FINDING.md).

## Explicit coordinator rerank diagnostic

The coordinator now forwards an explicitly requested rerank limit to every shard and includes the extra executor scoring in the reported totals; the default request remains unchanged. Three coordinator unit tests passed. A fresh two-instance local HNSW fixture compared a filtered, 1,000-candidate rerank with the forced sequential shard oracle and matched its merged top 30; the index-plus-executor counts summed correctly. This is diagnostic evidence on 400 synthetic rows, not a 100K distributed gate or evidence that the default ANN top-30 is exact.
