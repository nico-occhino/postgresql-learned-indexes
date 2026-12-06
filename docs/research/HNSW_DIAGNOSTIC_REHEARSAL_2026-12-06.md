# HNSW validation diagnostic: local rehearsal, 6 December 2026

Status: **engineering rehearsal, not a measurement.** Run on a disposable local copy of PostgreSQL 18.6 (Ubuntu
package) with the staged pgvector, overlays, `lmi` and task43 counter built from the stage of job 26336993 (source
`a766dea`), on the pinned 100K smoke plans (W1 `99bba940…`, W2 `b8598ed9…`) and the 100K-row corpus prefix. Validation
panels only; no test row was read. Its purpose: run the job's steps before the cluster does, so that the cluster job
fails on nothing a local run can catch.

## Two defects found and fixed

1. **Build step (the failure of 26336993).** `hnsw_diagnostic_build.sh` ran `hnsw_stop_overlay.py` as a script, so
   Python could not import `native.dli.experiments` (`ModuleNotFoundError: No module named 'native'`). It now runs as a
   module from the unpacked source tree, like the counter overlays. Locally: all four overlays apply, and the overlaid
   pgvector compiles and installs.
2. **Lost scan notices.** `observe()` removed its notice handler right after the traced query. Inside an explicit
   transaction psycopg leaves the unnamed portal open after the fetch; `hnswendscan`, which emits the distance and stop
   notices, runs only when the next statement closes the portal. The notices therefore arrived after the handler was
   gone, and every query failed with "missing scan-local observability". Shown directly: with the handler removed at
   once the notices arrive with the next statement; with one statement executed first they arrive inside the window.
   Fix: `SET LOCAL hnsw.trace_scored=off` now runs inside the capture window, before the handler is removed. The F-PG
   request code (`task43_filtered_request.py`, `task43_shard_query.py`) keeps its handler across the whole transaction
   and is not affected.

## A finding: the shared G1 is Qdrant's stored representation

With both fixes the rehearsal stopped at W1 batch 1, `val_ind_1`, query 5: "PostgreSQL exact filtered oracle
disagrees with shared G1". The plan's G1 gold and tie sets are computed on Qdrant's stored representation (each vector
normalised in float32, then stored as float16). PostgreSQL stores the raw `halfvec` and normalises at query time. Near
rank 30 the two orders can differ:

| id | Qdrant stored score | raw float16 cosine (PostgreSQL's representation) | in the plan's tie set |
|---|---:|---:|---|
| 11195 | 0.713484 | 0.713458 | yes |
| 4061 | 0.713477 | 0.713421 | yes |
| 11379 | 0.713417 | 0.713496 | no |

11379 is live and matches the filter; PostgreSQL's exact top 30 (and an independent float64 computation on the raw
float16 rows) contain it, the Qdrant-representation gold does not. Neither is wrong: each is exact in its own engine's
stored representation. Over snapshots 0–2 of both workloads (all 64 queries of all 13 validation sets),
**47 of 2,496 queries (1.9%)** disagree, spread over every set.

Consequence: any F-PG gate that requires PostgreSQL's exact result to agree with the shared G1 stops on boundary queries.
The diagnostic now records `exact_agrees_shared_g1` per query instead of stopping, and measures coverage against
PostgreSQL's own exact result, as it already did. What the F-PG protocol should use as gold is an author decision.

## Early strict / relaxed evidence (snapshots 0–2, local)

Coverage of PostgreSQL's exact top k_eff by the raw candidates at the registered cap L (192 queries per set and order):

| set | strict_order failures (missing ids) | relaxed_order failures (missing ids) |
|---|---:|---:|
| W1 val_cor_0.01 | 33 (50) | 0 |
| W1 val_cor_0.1 | 17 (31) | 5 (10) |
| W1 val_ind_0.003 | 17 (19) | 0 |
| W1 val_ind_0.01 | 17 (18) | 0 |
| W1 val_ind_0.03 | 29 (31) | 0 |
| W1 val_ind_0.1 / 0.3 / 1 | 2 / 3 / 2 | 2 / 3 / 2 |
| W2 val_ind_0.01 / 0.03 | 19 / 32 | 0 / 0 |
| W2 val_ind_0.1 / 0.3 / 1 | 10 / 5 / 0 | 2 / 2 / 0 |

- `strict_order` loses true neighbours under narrow and correlated filters; `relaxed_order` mostly does not.
- At broad filters both orders miss the same few queries (stop reason: the cap). That is HNSW's approximation at
  `ef_search` 1000, not ordering: no setting of the order makes HNSW exact, so a highest-work coverage gate cannot pass
  for HNSW in general. (In Qdrant, HNSW's known answer is Qdrant's exact search, not HNSW at its largest ef.)

These numbers are local and partial; the cluster diagnostic (all 21 snapshots) is the evidence of record.

## Cluster diagnostic 26337577 (evidence of record)

Source `97102fa` (the fixes above), cluster runtime 26336463, pinned 100K plans, all 21
snapshots of both workloads, all 64 queries of every validation set, `ef_search` 1000, `max_scan_tuples` 100,000,
`work_mem` 4MB, multiplier 64. Diagnostic only (`policy_changed: false`). 34,944 rows = expected; the job's SHA256SUMS
verified on 6 December 2026 before reading. Coverage of PostgreSQL's exact top k_eff by the raw candidates:

| set | queries | strict_order failures (missing ids) | relaxed_order failures (missing ids) | PG gold ≠ shared G1 | relaxed stop reasons |
|---|---:|---:|---:|---:|---|
| W1 val_cor_0.01 | 1,344 | 662 (1,984) | 33 (88) | 46 | cap 1,280, exhaustion 64 |
| W1 val_cor_0.1 | 1,344 | 404 (3,942) | **262 (3,397)** | 38 | cap 1,344 |
| W1 val_ind_0.003 | 1,344 | 380 (510) | 0 | 20 | cap 896, exhaustion 448 |
| W1 val_ind_0.01 | 1,344 | 387 (599) | 12 (12) | 21 | cap 1,280, exhaustion 64 |
| W1 val_ind_0.03 | 1,344 | 372 (557) | 29 (30) | 39 | cap 1,344 |
| W1 val_ind_0.1 | 1,344 | 60 (68) | 8 (8) | 34 | cap 1,344 |
| W1 val_ind_0.3 | 1,344 | 16 (16) | 16 (16) | 49 | cap 1,344 |
| W1 val_ind_1 | 1,344 | 16 (16) | 16 (16) | 45 | cap 1,344 |
| W2 val_ind_0.01 | 1,344 | 240 (355) | 0 | 10 | cap 320, exhaustion 1,024 |
| W2 val_ind_0.03 | 1,344 | 347 (566) | 0 | 22 | cap 1,344 |
| W2 val_ind_0.1 | 1,344 | 388 (681) | 12 (12) | 44 | cap 1,344 |
| W2 val_ind_0.3 | 1,344 | 209 (311) | 4 (4) | 28 | cap 1,344 |
| W2 val_ind_1 | 1,344 | 33 (38) | 2 (2) | 44 | cap 1,344 |
| **total** | **17,472** | **3,514 (9,643)** | **394 (3,585)** | **440 (2.5%)** | |

- The local result holds at full scale: `relaxed_order` cuts coverage failures from 20.1% to 2.3% of queries, which
  supports the approved amendment (HNSW `relaxed_order`; HNSW coverage measured, not gated).
- One exception the local snapshots did not show: **W1 val_cor_0.1** keeps 262 relaxed failures (19.5%), with 3,397
  missing ids, all stopped by the cap. Under the correlated 10% filter, the 1,000 candidates HNSW returns before the
  filter mostly fall outside the true filtered neighbourhood. This is HNSW's behaviour under correlation, reported as a
  result; it is not a defect and no knob is changed because of it.
- PostgreSQL's gold differs from the shared (Qdrant-representation) G1 on 440 of 17,472 queries (2.5%), in every set.
  This is consistent with the 1.9% of the local snapshots 0–2 and with the approved amendment's PostgreSQL G1.

## Time

Three snapshots per workload took about 8 minutes locally. W1 grows to 100K live points; the full run is projected
at 2.5–3 h, so the job's walltime is raised from 4 h to 10 h (within the 24 h rule).
