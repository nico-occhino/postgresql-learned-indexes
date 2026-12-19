# AG News and Llama in PostgreSQL: Euclidean and inner product, released 19 December 2026

A **follow-up to [A9-PG](A9_PG_RESULTS.md), not an original A9 confirmation**. The sealed build supports only cosine distance in E1, DLI-best
and S-LMI/4, so AG News (Euclidean) and Llama (inner product) had HNSW rows only. A new build on the separate branch adds both distances. Its
protocol was frozen on 16 December, after the A9-PG results on the five cosine datasets and Qdrant's results on these two were known.
W1 and W2 at seed 20261206, 1,000 test queries per batch, batches 1–20, one server, page reuse off. Protocol, analysis note and jobs are on the
branch `engineering/metrics-leak-20261216`, in `docs/research/task43/metrics/`. All 46 windows are verified.

**Agreement.** Two separate analyzers give the same 20 decisions, and 3,156 numbers agree within 5e-16 relative (Qdrant record `9d3626f93`).
`metrics.json` `315eb575…`, Qdrant `METRICS_PG_independent.json` `f785e813…`. Both hashes were committed before the peer's file was opened.
The tables below are taken from the Qdrant file. This side repeated the comparison on 19 December with its own script, over the 2,748 numbers of
the comparisons and the per-arm values: all agree within 5e-16 relative, with all 20 decisions.

## Summary

- **AG News: the claim of at least 10% less work than E1 holds** on both workloads, with 17% less on W1 and 30% less on W2. Qdrant decides the same.
- **AG News against HNSW:** worse on both, with 11–26 times the work and 13–32 times the latency. **Against S-LMI/4:** better on both,
  with 68–75% less work and 91–93% lower latency.
- **Llama: the claim fails.** DLI-best and E1 do the same work (1.002 and 1.000). To reach 0.90 both score most of the collection:
  about 90% of the live rows at batch 20 of W1 and 69% at batch 20 of W2. **The learned indexes save little there.**
- **Llama, HNSW never reaches 0.90** on either workload, so no ratio exists. This does not make DLI-best better than HNSW.
- **Llama against S-LMI/4:** twice the work on W1. The other three rows cannot be decided.

## DLI-best against E1 (A9-A, rule A, family 14)

| Dataset | Workload | Total work X/Y [95% CI] | Decision | Qdrant A9 [95% CI] | Qdrant's decision |
|---|---|---:|---|---:|---|
| AG News | W1 | 0.829 [0.820, 0.838] | supported | 0.841 [0.833, 0.850] | supported |
| AG News | W2 | 0.698 [0.692, 0.705] | supported | 0.756 [0.750, 0.761] | supported |
| Llama | W1 | 1.002 [1.001, 1.004] | not supported | 1.056 [1.055, 1.056] | not decidable (upper bound) |
| Llama | W2 | 1.000 [1.000, 1.000] | not supported | 1.112 [1.112, 1.112] | not decidable (upper bound) |

*Supported* needs a ratio of at most 0.90 and an interval below 1. No test compares the engines.

## DLI-best against HNSW (A9-B, rule B, family 56)

| Dataset | Workload | Total work X/Y [95% CI] | Decision | Latency X/Y [95% CI] | Decision |
|---|---|---:|---|---:|---|
| AG News | W1 | 26.3 [25.9, 26.8] † | worse | 31.8 [31.6, 32.1] † | worse |
| AG News | W2 | 11.0 [10.9, 11.2] † | worse | 13.4 [13.4, 13.5] † | worse |
| Llama | W1 | — | not attained | — | not attained |
| Llama | W2 | — | not attained | — | not attained |

## DLI-best against S-LMI/4 (A9-B, rule B, family 56)

| Dataset | Workload | Total work X/Y [95% CI] | Decision | Latency X/Y [95% CI] | Decision | Index work only |
|---|---|---:|---|---:|---|---:|
| AG News | W1 | 0.322 [0.316, 0.327] | better | 0.092 [0.092, 0.092] | better | 6.467 |
| AG News | W2 | 0.250 [0.246, 0.254] | better | 0.068 [0.067, 0.068] | better | 10.7 |
| Llama | W1 | 2.005 [1.994, 2.016] | worse | 0.825 [0.824, 0.830] | not decidable (upper bound) | 2.717 |
| Llama | W2 | 0.845 [0.836, 0.853] | not decidable (upper bound) | 0.180 [0.180, 0.181] | not decidable (upper bound) | 1.620 |

† HNSW already reaches 0.90 at its smallest setting in all 20 batches. Its true cost may be lower, so the ratio shown may be too small.
This cannot reverse a *worse* decision. *Better* needs the interval below 0.95, *worse* above 1.05.

- **Not decidable (upper bound):** S-LMI/4 reaches 0.90 at its smallest setting in 2 batches of Llama W1 and 4 of W2. Its true cost may be
  lower, so "better" cannot be claimed.
- **Index work only** leaves out the delta table that S-LMI/4 scans. There S-LMI/4 does less work than DLI-best in every row, as in A9-PG.

## Mean per arm at the first setting that reaches 0.90 (descriptive)

| Dataset | Workload | Arm | Work | Latency, ms |
|---|---|---|---:|---:|
| AG News | W1 | E1 | 21,209 | 19.92 |
| AG News | W1 | DLI-best | 17,579 | 16.26 |
| AG News | W1 | S-LMI/4 | 54,676 | 176.63 |
| AG News | W1 | HNSW | 667 † | 0.51 † |
| AG News | W2 | E1 | 10,635 | 12.15 |
| AG News | W2 | DLI-best | 7,425 | 8.67 |
| AG News | W2 | S-LMI/4 | 29,702 | 128.51 |
| AG News | W2 | HNSW | 672 † | 0.65 † |
| Llama | W1 | E1 | 132,512 | 34.24 |
| Llama | W1 | DLI-best | 132,787 | 31.25 |
| Llama | W1 | S-LMI/4 | 66,228 | 37.88 |
| Llama | W1 | HNSW | not reached | — |
| Llama | W2 | E1 | 17,084 | 4.88 |
| Llama | W2 | DLI-best | 17,084 | 4.50 |
| Llama | W2 | S-LMI/4 | 20,225 | 24.98 |
| Llama | W2 | HNSW | not reached | — |

## Limits

- **Llama HNSW:** at `ef_search` 1,000, the largest setting, mean recall falls from 0.55 to 0.38 over batches 1–20 of W1 and is 0.57–0.69 on W2
  (values from the Qdrant record). Batch 0 also misses 0.90. Larger settings were not in the frozen grid.
- **Llama W1 HNSW passed here** under the tie width adopted after its failure on the sealed build
  ([diagnostic](primary/LLAMA_DIAGNOSTIC_2026-12-15.md)). These HNSW runs are new and are not pooled with the released ones.
- **S-LMI/4 on Llama W2** gave 3 empty replies (batch 8, 1 probe). They count as recall 0 under the existing rule.
- One stream seed per dataset. Jobs ran on several AMD processor models; read latency with that in mind.
- CLI and C-CLI did not run. Page reuse was off, so index sizes of E1 and DLI-best include unreachable pages ([check](PAGE_REUSE_RESULTS.md)).
