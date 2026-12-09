# D-PG distributed-scale results (PostgreSQL, 1M) — work cells released; latency pending

**Status: work cells released, 9 December 2026; latency cells pending the single-cluster rerun.** Two analyzers agree:
`native/dli/experiments/analyze_task43.py dpg` (job 26415851; input list `dpg_inputs.json` `7eeb42fa…1b09`, output
`DPG.json` `8d9e4bbbfd0cddf120f7dfb0bbf71177e3c45c2f04e068deda109952701c7d6f`) and the Qdrant side's independent
`t43_independent.py` (output `9a895284…0ced`, committed before it opened `DPG.json`; record `5fb10dd28`): **18
comparisons, 618 values, 0 disagreements at 1e-9, identical decisions** ([cross-check request](../TASK43_CROSS_CHECK_REQUEST.md)).
The latency cells are confounded by inter-cluster placement (manifest, 9 December) and come from the single-cluster
rerun (26424103–26424127) under the dated note of 9 December; fallback on 2 January 2027 (protocol).

- **Protocol.** [PREREGISTRATION_TASK43_DRAFT.md](../PREREGISTRATION_TASK43_DRAFT.md), "Distributed scale — D-PG",
  the D-PG main design amendment and the HNSW build note (7 December 2026).
- **Design.** One PostgreSQL server per node, research coordinator, shards by splitmix64(id) mod S; S = 1, 2, 4;
  DLI-best and HNSW; 1M W1 primary plan, test panel, batches 1–20; work = summed shard scores, latency = client
  end-to-end, median s[⌊n/2⌋] at the W@0.90 grid point.
- **Execution.** 25 query-range parts (26377786–810), merged per batch; local rehearsal of the parts in
  [DPG_MAIN_LOCAL_REHEARSAL_2026-12-07.md](DPG_MAIN_LOCAL_REHEARSAL_2026-12-07.md).

## 0. Jobs, gates, nodes and analysis
- Per part: gates, node CPU models, co-location evidence: *pending*.

## 1. Family D-PG (18): work cells (released)
Work W = summed shard scored vectors per request at the W@0.90 grid point of each batch (C1); R = paired
batch-stratified ratio X / Y over batches 1–20 (10,000 resamples, seed 20261204); "worse" = X does more work than Y
beyond the margin; "not decidable (upper bound)" = the A2 bound rule (an arm's W is only an upper bound in its batches).

| X vs Y | R (work) | 95% interval | Bonferroni interval (18) | Batches attained | Decision |
|---|---:|---|---|---:|---|
| DLI-best S = 2 vs S = 1 | 2.183 | [2.152, 2.217] | [2.136, 2.233] | 20/20 | worse |
| HNSW S = 2 vs S = 1 | 1.954 | [1.947, 1.959] | [1.942, 1.963] | 20/20 | not decidable (upper bound; worse before the bound rule) |
| DLI-best vs HNSW, S = 2 | 27.211 | [26.832, 27.624] | [26.640, 27.834] | 20/20 | worse |
| DLI-best S = 4 vs S = 1 | 2.555 | [2.518, 2.592] | [2.498, 2.612] | 20/20 | worse |
| HNSW S = 4 vs S = 1 | 3.761 | [3.746, 3.770] | [3.736, 3.776] | 20/20 | not decidable (upper bound; worse before the bound rule) |
| DLI-best vs HNSW, S = 4 | 16.547 | [16.355, 16.747] | [16.273, 16.840] | 20/20 | worse |
| the three S = 8 work cells | — | — | — | — | not run (preregistered) |

- **Reading:** splitting the 1M collection over S shards multiplies the total work of a request: DLI-best by 2.18 at
  S = 2 and 2.55 at S = 4, HNSW by 1.95 and 3.76 (an upper bound: HNSW's W is bounded in every batch). DLI-best does
  27.2 times HNSW's work at S = 2 and 16.5 times at S = 4 (derived from the rows above; the gap narrows because
  DLI-best's total work grows more slowly with S than HNSW's in this run).
- Work counts scored vectors and does not depend on placement; the single-cluster rerun must reproduce every per-query
  `scored_total` exactly (dated note), so it can only confirm these cells.

## 2. Family D-PG: latency cells
*Pending the single-cluster rerun and its independent check* (the originals' latency rows are not reported; see the
manifest, 9 December, for why). The six S = 8 latency cells are not run.

## 3. Limits
- Not native PostgreSQL distributed MVCC; no distributed snapshot.
- HNSW S = 2 and S = 4 halves come from two independent random builds (dated note).
- Host heterogeneity and co-located jobs can affect latency; the original parts ran across clusters (manifest,
  9 December), which is why their latency is replaced by the single-cluster rerun.
- One seed, one 1M collection, W1 primary plan, test panel; S = 1, 2, 4 only.
