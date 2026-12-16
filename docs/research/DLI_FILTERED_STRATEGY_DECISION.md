# Decision from the sealed 60K filtered-search fixture

27 November 2026. Keep exact SQL available for highly selective filters.
On this fixture, exact scoring at an estimated 0.1% or 1% delivered full
recall with 60 or 600 qualifying scores and no retry. A fixed 1% production
threshold remains unvalidated. At 10% and 50%, neither candidate strategy
established a reliable high-recall path. Keep the production planner
unchanged while the maintenance replication and frozen R3 results are pending.

## Design

PostgreSQL 18.6, release vector.so SHA-256
61aaee53adc02d0e6ff3a98b042320e0c72c4a025a1f5b12ceb8b9f5cdc3722e.
The fixture uses the existing 60,000 SISAP23 halfvec rows and four held-out
queries. It uses a modular ID predicate and a predicate correlated with
proximity to the first query. Exact rank is computed in an unindexed temp
table before the temporal heap is loaded in 5K batches. This preserves all
ranks and avoids replacing every tuple ID after ingestion. An exploratory
run updated those ranks in the indexed heap. Its scans scored up to all
60K replacement postings from the buffer. That run diagnosed a fixture
artifact and was excluded from the sealed-index comparison.

The reference disables index paths and verifies a sequential heap scan.
Each candidate pass uses the named DLI index and materializes the candidate
prefix. PostgreSQL filters and reranks that prefix by stored-halfvec
distance then ID. The scaled cap is ceil(30 / supplied selectivity), with
a DLI budget of at least 3,500. Iteration requests increasing prefixes
with budgets 300, 1K, 3.5K, 7K and 14K, truncates the last budget against
remaining work and stops on 30 qualifying rows or a 20K cumulative work
threshold. Work counts every traced DLI score plus every exact rerank score,
including repeat scores from earlier passes. Whole buckets overshoot
the remaining effort in some cases. The last observed overshoot was at most
899 scores. The exact switch uses the scaled policy above 1%. An underfilled
approximate result triggers an actual exact fallback checked against the gold.

## Measured results

Each row pools four queries across two predicates. Recall and missing rows
refer to the primary result before fallback. The final work column includes
verified exact rescoring for each underfill. Every exact search visits all
60K heap tuples, so these score counts cannot determine a latency threshold.

| Selectivity | Strategy | Mean recall@30 | Underfilled / 8 | Missing rows | Mean scored work | With fallback |
|---:|---|---:|---:|---:|---:|---:|
| 0.1% | Scaled cap | 63.75% | 3 | 33 | 30,196 | 30,219 |
| 0.1% | Iterative | 21.25% | 7 | 166 | 18,400 | 18,453 |
| 0.1% | Exact switch | 100% | 0 | 0 | 60 | 60 |
| 1% | Scaled cap | 27.92% | 3 | 39 | 4,083 | 4,308 |
| 1% | Iterative | 24.17% | 1 | 30 | 7,926 | 8,001 |
| 1% | Exact switch | 100% | 0 | 0 | 600 | 600 |
| 10% | Scaled cap and switch | 42.50% | 5 | 77 | 4,077 | 7,827 |
| 10% | Iterative | 20.00% | 0 | 0 | 3,105 | 3,105 |
| 50% | Scaled cap and switch | 69.17% | 4 | 35 | 4,054 | 19,054 |
| 50% | Iterative | 48.33% | 0 | 0 | 835 | 835 |

All eight prepared-statement plans took Seq Scan plus ordered top-k. Custom
heap row estimates were 63, 628, 5,995 and 30,170 across the four selectivities
against 60, 600, 6,000 and 30,000 observed. The generic plan estimated 20,000
throughout. A future rule using a per-query selectivity estimate needs a
defined behavior when the bound parameter is unavailable. The explicit
fixture decision used the known predicate fraction.

Finding 30 eligible rows solves underfill only. The 10% and 50% iterative
cases returned all 30 yet missed many exact neighbors. A follow-up production
design would need an incremental scan that avoids rescoring a prefix, a cap
with a defined overshoot contract, and recall/latency evidence at multiple
work levels and predicate distributions. These measurements support the exact
fixture decision at ≤1%, with no production change.

## Reproduction

Run the following in the project with psycopg and NumPy and a fresh private
PostgreSQL socket. The archive holds 96 strategy rows and eight actual
prepared plans with BUFFERS, plus startup and server logs. Comparison SHA-256
4251e3f477ee8b7fc60b4b89ae67b38b8a1bdb68a6dac8edc5dd2c3bbf1ca91b.
The raw archive is in the WSL research archive 2026-11-27-pg-filtered-decision.

```shell
python -m native.dli.experiments.filtered_rerank_fixture \
  /path/to/corpus.f16le /new/path/comparison.jsonl --compare-strategies
```
