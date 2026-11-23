# Temporal DLI query quality at 10.12M: results (job 25859979)

**Verdict (test set, decision rules frozen in
[PREREGISTRATION_TEMPORAL_QUALITY.md](PREREGISTRATION_TEMPORAL_QUALITY.md)):**

- **R1a supported.** The multi-level penalty reproduces in PostgreSQL. PostgreSQL E1 needs
  **2.35×** the work of Qdrant's static LMI with the same bucket total to reach mean
  Recall@30 = 0.90 (paired 95% CI [1.88, 3.19]; lower bound > 1.5). Qdrant's own E1
  measured 2.40× [2.03, 2.79].
- **R1b inconclusive**, as the power note anticipated. PostgreSQL E1 / Qdrant E1 work at
  target = **0.979** [0.802, 1.300]. The lower bound is inside the [0.80, 1.25]
  equivalence interval; the upper bound exceeds it by 0.05. This is not evidence of a
  difference: the point estimate is 2% below Qdrant.
- **R2: no detectable recall difference at any budget.** PostgreSQL − Qdrant mean
  Recall@30 lies between −0.011 and +0.002 at the ten budgets; every 95% CI contains 0
  (widest [−0.033, +0.014] at 10K).

**Interpretation.** Two independent implementations of the same algorithm, with
separately trained routers, independent storage engines and different scoring code,
build the same Bentley–Saxe topology and produce work–recall curves that agree within
about one recall point and a few percent of work at every budget. The ~2.4× penalty of E1
over a single static LMI is therefore a property of the E1 design (several independently
routed levels under one global budget with the code-faithful aⁱ⁻¹ priority), not an
artifact of the Qdrant implementation.

## Provenance

| Item | Value |
|---|---|
| Job | `25859979.pbs-m1.metacentrum.cz`, node `haldan11`, 8 CPUs / 192 GiB / 400 GiB SSD, PBS exit 0, walltime 2:47:37, CPU 3:36:22, PBS memory 126.4 GiB |
| Source | `d8d4bc745209`; stage `stage-temporal-quality-d8d4bc745209.PvZxAQOi`, manifest `b9bff244…` |
| Native binary | `vector.so` `ec88687c…`, byte-identical to the validated job 25840511 (with SIF, runtime, Python, wheels) |
| Data | SISAP23 10,120,191 × 768 Float16, `f5868d6e…` |
| Quality inputs | manifest `03157f6f…`; Qdrant Emma-path cohorts reproduced bit for bit (val 900–931, test 9000–9255); official top-30 gold |
| Qdrant reference | job 25827532, `E1/frontier/rows.jsonl` `a52570bf…` (fixture `tests/fixtures/qdrant_emma_10m_e1_rows.jsonl`) |
| Archive | MetaCentrum `postgresql-native-temporal-dli-20261121/runs/25859979.pbs-m1.metacentrum.cz/`; local copy `results/dli-10m-quality/` (ignored); `ARTIFACTS.SHA256` and `DRIVER.SHA256` verify on both machines |

## Validation

- Driver, independent replay and quality validator all passed: 2,024 publications
  replayed, three exhaustive SQL score-order audits (0 tie permutations), 288 queries ×
  10 budgets complete, timed IDs equal traced IDs everywhere, work ≥ budget and monotone,
  zero fallbacks, named index on every budget, sequential exact plan.
- PostgreSQL exact SQL vs official gold: mean top-30 overlap 0.99987 (test), 1.0 (val).
  Work at target against exact SQL equals the official-gold value (79,889).
- Topology: learned levels 220,000 / 4,400,000 / 5,500,000 in 100 / 1,000 / 10,000
  buckets, 191 buffered rows; 206 trainings and 1,818 router reuses, as in Qdrant.

## Curves (test, 256 queries, official gold)

| Budget | PG work | Qdrant work | PG R@30 | Qdrant R@30 | Δ R@30 [95% CI] | PG p50 / p95 ms |
|---:|---:|---:|---:|---:|---:|---:|
| 10K | 12,652 | 12,493 | 0.669 | 0.679 | −0.010 [−0.033, +0.014] | 14.3 / 18.1 |
| 20K | 22,489 | 22,566 | 0.766 | 0.776 | −0.011 [−0.030, +0.008] | 20.8 / 24.4 |
| 40K | 42,342 | 42,790 | 0.846 | 0.851 | −0.005 [−0.021, +0.011] | 34.6 / 39.5 |
| 57K | 59,423 | 59,704 | 0.880 | 0.878 | +0.002 [−0.014, +0.017] | 45.9 / 51.5 |
| 80K | 82,565 | 82,628 | 0.903 | 0.901 | +0.002 [−0.015, +0.017] | 62.1 / 69.3 |
| 113K | 115,734 | 115,626 | 0.920 | 0.928 | −0.007 [−0.022, +0.005] | 84.3 / 91.8 |
| 160K | 162,496 | 162,612 | 0.937 | 0.944 | −0.007 [−0.020, +0.005] | 116.6 / 127.2 |
| 226K | 228,569 | 228,451 | 0.951 | 0.957 | −0.006 [−0.019, +0.005] | 161.6 / 174.7 |
| 320K | 322,658 | 322,566 | 0.960 | 0.968 | −0.009 [−0.021, +0.002] | 227.5 / 243.6 |
| 640K | 642,266 | 642,450 | 0.975 | 0.981 | −0.005 [−0.018, +0.004] | 453.3 / 480.4 |

Work at target (R@30 = 0.90): PostgreSQL E1 79,889; Qdrant E1 81,580; Qdrant static
34,023. Buffer share of work at target ≤ 0.24% (191 rows). PostgreSQL exact SQL: p50
2,348 ms, p95 2,375 ms. Latencies are server-side and descriptive; no cross-engine speed
ratio is computed (different timer boundaries and hardware).

Validation set (32 queries, secondary): PG 33,617 vs Qdrant 29,482 work at target;
R1a 2.32 [1.49, 3.47] and R1b 1.14 [0.77, 1.73], both inconclusive, as expected from 32
queries (24% of R1a resamples fell outside the measured range).

## Engineering observations

- **Default planner:** still a sequential scan; every measurement used the forced named
  index path (audit §6).
- **Page census:** 2,039,405 unclassified unreachable pages out of 4,905,316 — identical
  to job 25828450's count. The drained-buffer leak (audit §2) is deterministic.
- **Resources:** ingestion 7,827 s (2.2 h, vs 5.0 h on alfrid2 in 25840511: same binary,
  different node); index 37.4 GiB; maintenance WAL 214.4 GiB; sampled cgroup peak
  124.7 GiB; work directory peak 104.7 GiB. Quality phase 1,401 s (exact 678 s).

## Limits

One run per engine, independent training draws, so R1b cannot separate training variance
from implementation effects. Float32 queries are cast to halfvec in PostgreSQL; Qdrant
scores Float32 queries against Float16 storage. 256 test queries; no repeated runs. No
static comparator was built in PostgreSQL: R1a uses Qdrant's `static_flat` on the same
queries, which is justified by the matched curves above but is still a cross-engine
reference.
