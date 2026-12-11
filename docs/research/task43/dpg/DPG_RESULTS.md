# D-PG distributed-scale results (PostgreSQL, 1M) — work and confirmatory latency cells released

**Status: work cells released 9 December 2026; confirmatory latency cells released 11 December 2026 from the original runs (preregistered fallback, with the cross-cluster limitation); the single-cluster rerun is a descriptive sensitivity analysis (§2b; agreed 11 December).** Two analyzers agree:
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

## 2. Family D-PG: confirmatory latency cells (original runs; preregistered fallback, dated note of 11 December)
From the same agreed output as §1 (`DPG.json` `8d9e4bbb…7d6f`; both analyzers agree on these values and decisions).
Latency L = client end-to-end median s[⌊n/2⌋] per batch at the W@0.90 grid point; R = paired batch-stratified ratio.

| X vs Y | R (latency) | 95% interval | Bonferroni interval (18) | Batches | Decision |
|---|---:|---|---|---:|---|
| DLI-best S = 2 vs S = 1 | 3.677 † | [3.692, 4.010] | [3.638, 4.098] | 20/20 | worse |
| HNSW S = 2 vs S = 1 | 26.675 † | [9.674, 20.789] | [7.189, 23.265] | 20/20 | not decidable (upper bound; worse before the bound rule) |
| DLI-best vs HNSW, S = 2 | 1.388 † | [1.882, 4.031] | [1.687, 5.448] | 20/20 | worse |
| DLI-best S = 4 vs S = 1 | 4.163 | [4.124, 4.183] | [4.112, 4.196] | 20/20 | worse |
| HNSW S = 4 vs S = 1 | 47.316 † | [26.560, 40.217] | [23.421, 43.307] | 20/20 | not decidable (upper bound; worse before the bound rule) |
| DLI-best vs HNSW, S = 4 | 0.886 † | [1.041, 1.574] | [0.965, 1.783] | 20/20 | not decidable (upper bound; inconclusive before the bound rule) |
| the three S = 8 latency cells | — | — | — | — | not run (preregistered) |

Per-arm medians of the per-batch latency (ms, batches 1–20; descriptive): DLI-best 14.57 (S = 1), 52.86 (S = 2),
59.13 (S = 4); HNSW 1.41, 37.60, 66.74.

**Limitation (stated beside every latency cell).** The original parts ran across clusters and sites: the protocol's
one-AMD-cluster requirement was not enforced by the job script (manifest, 9 December). A query's client latency then
includes inter-cluster round trips: per-shard `shard_client_ns − shard_server_ns` of 37–67 ms on cross-cluster shards
against 1–2 ms within a cluster (per-part table: Qdrant repository,
`research/dli/final_benchmark/pg_task43_independent/DPG_LATENCY_DIAGNOSTIC_2026-12-09.md`). Query-range parts of one
(arm, S) ran on different node sets, so each batch's median comes from a mixture of fast and slow halves, and the
resampling moves it between the modes; in the five rows marked † the point estimate lies outside its own interval.
**These latency cells mostly measure placement, not the index; the work cells (§1) are unaffected.**

## 2b. Descriptive sensitivity: the single-cluster rerun (no decisions)
The author's single-cluster rerun (26424103–26424127; every part within one cluster; per-shard round trip 0.65–2.81
ms), analysed with the same estimator as a **descriptive sensitivity analysis** (dated note of 11 December): job
26457242, input list `dpg_rerun_inputs.json` `700da7bf…955c`, output `DPG-RERUN.json` `41beee07…efae`. **Agreed** by
the Qdrant side's local check (output `ef6ade60…b220`, committed `b31042df0` before opening ours; 618 values equal at
1e-9; the only differences are decision labels: descriptive here, as the author's rule requires; record `6f718e249`).
**These rows carry no decision and do not replace §2.**

| X vs Y | Latency R (rerun) | 95% interval | Work R (rerun; the agreed work cells are §1) |
|---|---:|---|---:|
| DLI-best S = 2 vs S = 1 | 1.166 | [1.161, 1.171] | 2.175 |
| HNSW S = 2 vs S = 1 | 1.917 ‡ | [1.909, 1.925] | 1.921 ‡ |
| DLI-best vs HNSW, S = 2 | 5.605 ‡ | [5.581, 5.631] | 27.413 ‡ |
| DLI-best S = 4 vs S = 1 | 1.207 | [1.203, 1.211] | 2.542 |
| HNSW S = 4 vs S = 1 | 2.425 ‡ | [2.412, 2.438] | 3.709 ‡ |
| DLI-best vs HNSW, S = 4 | 4.588 ‡ | [4.566, 4.610] | 16.595 ‡ |

‡ an upper bound on HNSW in every batch (A2). Batches attained 20/20 in every row. Per-arm median of the per-batch
latency (ms): DLI-best 13.34 / 15.05 / 15.60 at S = 1 / 2 / 4; HNSW 1.42 / 2.71 / 3.45.

**Reading (descriptive).** Without the inter-cluster stall, sharding costs DLI-best about 17% (S = 2) and 21% (S = 4)
in client latency while its total work grows 2.2–2.5 times; HNSW's latency grows 1.9 and 2.4 times; and DLI-best is
4.6–5.6 times slower than HNSW per request. The confirmatory cells of §2 (original runs) are 3.7 and 4.2 for DLI-best
S = 2 and S = 4 against S = 1: the difference is the cross-cluster round trips, which is why those cells carry the
limitation. The rerun's work ratios agree with the agreed work cells within about 1% (training realisation;
[diagnosis](../TRAINING_NONDETERMINISM_2026-12-10.md)); the agreed work cells (§1) are unchanged.

## 3. Limits
- Not native PostgreSQL distributed MVCC; no distributed snapshot.
- HNSW S = 2 and S = 4 halves come from two independent random builds (dated note).
- Host heterogeneity and co-located jobs can affect latency; the original parts ran across clusters (manifest,
  9 December), which is why their latency is replaced by the single-cluster rerun.
- One seed, one 1M collection, W1 primary plan, test panel; S = 1, 2, 4 only.
