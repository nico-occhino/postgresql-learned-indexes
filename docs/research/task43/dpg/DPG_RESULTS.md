# D-PG distributed-scale results (PostgreSQL, 1M) — skeleton, no results yet

**Status: skeleton.** No number enters this document before the independent analyzer agrees with
`native/dli/experiments/analyze_task43.py dpg` ([cross-check request](../TASK43_CROSS_CHECK_REQUEST.md)).

- **Protocol.** [PREREGISTRATION_TASK43_DRAFT.md](../PREREGISTRATION_TASK43_DRAFT.md), "Distributed scale — D-PG",
  the D-PG main design amendment and the HNSW build note (7 December 2026).
- **Design.** One PostgreSQL server per node, research coordinator, shards by splitmix64(id) mod S; S = 1, 2, 4;
  DLI-best and HNSW; 1M W1 primary plan, test panel, batches 1–20; work = summed shard scores, latency = client
  end-to-end, median s[⌊n/2⌋] at the W@0.90 grid point.
- **Execution.** 25 query-range parts (26377786–810), merged per batch; local rehearsal of the parts in
  [DPG_MAIN_LOCAL_REHEARSAL_2026-12-07.md](DPG_MAIN_LOCAL_REHEARSAL_2026-12-07.md).

## 0. Jobs, gates, nodes and analysis
- Per part: gates, node CPU models, co-location evidence: *pending*.

## 1. Family D-PG (18; S = 8 cells not run)
*Pending agreement.*

## 2. Per arm (descriptive): W and latency per S
*Pending agreement.*

## 3. Limits
- Not native PostgreSQL distributed MVCC; no distributed snapshot.
- HNSW S = 2 and S = 4 halves come from two independent random builds (dated note).
- Host heterogeneity and co-located jobs can affect latency.
