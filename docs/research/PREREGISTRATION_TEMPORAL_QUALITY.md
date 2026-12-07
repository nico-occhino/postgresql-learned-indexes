# Preregistration: temporal DLI query quality at 10.12M (PostgreSQL vs Qdrant)

**Status:** frozen before any 10M quality result exists (2026-11-22). Changes after
results are amendments, listed at the end with their reason.

## 1. Question

Qdrant's Emma-path study (nico-occhino/qdrant `research/dli/emma_path`, job 25827532)
found that a Sommerová-faithful DLI (E1: buffer b = 5,000, arity a = 10, Bentley–Saxe
cascade, router reuse on occupied levels) needs **2.40×** the scored work of a static LMI
with the same bucket total to reach mean test Recall@30 = 0.90 (81,580 vs 34,023; paired
bootstrap 95% CI [2.03, 2.79]). Is that multi-level penalty a property of the algorithm,
or of the Qdrant implementation?

PostgreSQL implements the same E1 algorithm independently (native `dli` access method,
external PyTorch/FAISS trainer, MVCC/WAL-backed publication). Its validated 10M ingestion
(job 25840511) produced the same Bentley–Saxe topology as Qdrant: learned levels of
220,000 / 4,400,000 / 5,500,000 points in 100 / 1,000 / 10,000 buckets, plus a 191-row
buffer tail. It has never measured query quality at 10M. This run adds that measurement.

## 2. What is frozen

- **Native code:** the deployed `vector.so`, SQL extension files and PostgreSQL runtime
  are byte-identical to the 25840511 deployment (hashes checked at staging against stage
  `stage-temporal-full10m-1865196.O8SPjBDx`). Only Python driver, validation and
  analysis code changes. The ingestion path is unchanged: 2,024 publications of 5,000
  rows, posting recycler on, `--training-export sample`, 8 trainer threads, final
  191-row mutable tail, the same three exhaustive SQL audits.
- **Data:** SISAP23 LAION2B CLIP-768 Float16, 10,120,191 rows, corpus SHA-256
  `f5868d6e…`; PostgreSQL row id = 1-based source row, identical to the official gold IDs.
- **Queries:** the Qdrant Emma-path cohorts, reproduced bit for bit from the canonical
  PostgreSQL query file (`1693d873…`, rows 20–9999): validation rows 900–931 (32,
  `490ff00b…`), test rows 9000–9255 (256, `cc3d59d2…`). Warm-up rows 20–39. Float32
  query text is cast to `halfvec` by the server, as in the static PostgreSQL campaigns.
- **Gold:** official SISAP23 top-30 (Float64 over the source vectors), the Qdrant
  Emma-path files (val `20b8f63e…`, test `6cb69bc2…`). PostgreSQL exact SQL top-30 over
  the stored halfvec rows is recorded as the secondary reference.
- **Budgets (`dli.temporal_budget`, whole buckets, minimum):** 10K, 20K, 40K, 57K, 80K,
  113K, 160K, 226K, 320K, 640K (the Qdrant 10M grid).
- **Routing policy:** the native temporal scan's fixed rule (within-level softmax × aⁱ⁻¹
  with one-based i, buffer priority 1, equal priorities by level then bucket), which is
  Sommerová's code rule and Qdrant's `mdn_code` (docs/research/architecture/SOMMEROVA_CODE_FIDELITY.md).
- **Work** = candidates scored per query (`scored` in the native trace; Qdrant's
  `scored_total`). Buffer work is bounded above by the 191 buffered rows.
- **Target and interpolation:** mean test Recall@30 = 0.90 vs official gold; the mean
  curve is interpolated linearly in realized work between the two bracketing budgets,
  never extrapolated. Code: `native/dli/experiments/analyze_temporal_quality.py`, a
  verbatim port that reproduces Qdrant's in-job work-at-target from Qdrant's rows to six
  decimals (`tests/test_temporal_quality_analysis.py`).
- **Bootstrap:** paired over the 256 test queries (same query index in both engines),
  10,000 resamples, seed 20261120 (the Qdrant seed).
- **Qdrant reference rows:** `tests/fixtures/qdrant_emma_10m_e1_rows.jsonl`, extracted
  from the 25827532 archive file `E1/frontier/rows.jsonl` (`a52570bf…`).

## 3. Measurement protocol (after full ingestion, same backend, quiescent table)

1. `ANALYZE live`; record the default planner's plan for one query (reported, not gated).
2. Exact SQL top-30 for all 288 queries (forced sequential scan; plan checked).
3. For each budget: one `EXPLAIN (ANALYZE, BUFFERS)` plan check on the named index with
   the trace, then one traced, untimed scan per query (IDs and work).
4. Timed pass: budgets in a seeded random order (seed 20261122); per budget, 20 warm-up
   queries, then the 288 queries in shuffled order, timed server-side by `clock_timestamp`.
5. The independent validator (`validate_temporal_quality.py`) must pass: complete
   query × budget grid, 30 distinct in-range IDs, timed IDs = traced IDs, work ≥ budget
   and monotone in budget, zero fallbacks, named-index plans, sequential exact plan,
   PostgreSQL exact vs official gold mean top-30 overlap ≥ 0.99.

## 4. Hypotheses and decision rules (test set)

Let W_PG = PostgreSQL E1 work at target, W_Q = Qdrant E1 `mdn_code` work at target
(81,580), W_S = Qdrant E1 `static_flat` work at target (34,023).

- **R1a (primary): the multi-level penalty reproduces in PostgreSQL.** Paired ratio
  W_PG / W_S. Supported if the 95% CI lower bound is > 1.5. Not supported if the upper
  bound is < 1.5. Otherwise inconclusive.
- **R1b (replication of magnitude): equivalence of the two E1 implementations.** Paired
  ratio W_PG / W_Q. "Replicated" if the whole 95% CI lies in [0.80, 1.25]; "not
  replicated" if it lies entirely outside; otherwise "inconclusive".
  *Power note, stated before results:* Qdrant's own work-at-target CI on these queries
  is about ±27%; a paired ratio between correlated structures was about ±16% (E1 vs
  static on Qdrant). R1b can therefore conclude "replicated" only if the point estimate
  is within roughly ±7% of 1. An "inconclusive" R1b is an expected, reportable outcome.
- **R2 (secondary, precise): per-budget recall difference.** Mean test Recall@30
  (official gold) PostgreSQL minus Qdrant `mdn_code`, at each of the ten budgets, with
  paired bootstrap 95% CIs. Also realized mean work per budget for both engines.
- **R3 (descriptive):** buffer share of work at target (upper bound 191 / W_PG); Recall@10
  and Recall@30 against PostgreSQL exact SQL; p50/p95/p99 server-side latency per budget;
  exact SQL latency; default planner choice.

No Qdrant-vs-PostgreSQL latency ratio is computed: timer boundaries, hardware and cache
protocols differ (docs/research/static/STATIC_CROSS_ENGINE_COMPARABILITY.md).

## 5. Interpretation limits stated in advance

- Each engine trained its own routers (independent seeds and sample draws). R1b therefore
  compares two single draws of the full pipeline; training variance is not separated
  from implementation differences.
- One run, one node, one ingestion order. No repeated-run variance.
- Float32 queries are cast to halfvec in PostgreSQL; Qdrant scores Float32 queries
  against Float16 storage. Near-ties can differ; the official gold is shared.
- `shared_buffers = 2GB` is kept from the validated ingestion run; the 192 GiB node keeps
  the 40 GB index in the OS page cache. Latency is descriptive only.

## 6. Resources and gates

8 CPUs, 192 GiB RAM, 400 GiB node-local SSD, 24 h (q_1d), as job 25840511 (5:11:23 wall,
118.8 GiB PBS memory, 102 GiB peak sampled work directory). The query phase is estimated
at under 1 h. Local 1M rehearsal (full cohorts, full budget grid): exact SQL 203 s (0.69 s/query, scales with rows: ≈ 34 min at 10M); traced and timed passes ≈ 7 min each (scale with budget, not rows); total 1,030 s; all validator checks passed. The
startup resource gate (`validate_temporal_scale_gate.py`) against the 5.5M job 25828252
is unchanged. Submission requires the user's explicit approval.

## 7. Amendments

None to the design. Operational note: MetaCentrum refuses direct submission to `q_1d`; the
job was submitted without `-q` and routed to `q_1d` (job 25859979). Results:
[DLI_10M_QUALITY_RESULTS.md](DLI_10M_QUALITY_RESULTS.md).
