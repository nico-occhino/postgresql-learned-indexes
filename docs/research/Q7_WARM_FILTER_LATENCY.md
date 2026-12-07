# Q7 exploratory warm filtered latency

**Exact SQL was faster at every tested selectivity.** This local run
did not locate a crossover between 10% and 50%. At 30% and 50%,
the routed arm used fewer distance evaluations while achieving lower
recall, yet it still took longer. Scored-vector work alone does not
price heap fetches, materialization, reranking and sorting.

## Protocol

Use the [shared Q7 fixture](shared_questions/FILTER_FIXTURE_SPEC.md) with the same 60K
stored halfvec inputs, 32 held-out queries and seeded integer ranks.
This extension evaluates filter ranks ≤6K, 12K, 18K and 30K. Both
arms ran in one private PostgreSQL 18.6 instance on one WSL host using
release vector.so SHA-256
61aaee53adc02d0e6ff3a98b042320e0c72c4a025a1f5b12ceb8b9f5cdc3722e.

The exact arm used a sequential heap scan and ordered by cosine and
ID. Routing used the named temporal DLI index and a materialized cap
of min(budget, 60K), followed by predicate evaluation and cosine/ID
reranking. An untimed quality screen selected the first measured
budget achieving mean Recall@30 ≥0.90 and the first reaching exactly
1.0, without interpolation. The two budgets and exact each had 32
warm-ups and three timed repeats per query. A fixed per-selectivity
seed shuffled query/arm order separately each round. A PostgreSQL
PL/pgSQL clock measured dynamic statement planning and execution
inside the server, excluding the outer client round trip and separate
work instrumentation. Each timed execution reproduced the screened
IDs. Fallback was disabled.

## Results

The p50/p95 figures pool 96 timed requests per cell. The paired
difference is the median across query-specific median differences
(routed minus exact), with 10,000 paired query bootstrap draws.
All arms filled k. Timings and the budget screening use the same
32-query cohort, so the choice of budget is exploratory.

| Selectivity | Exact p50 / p95 ms | First ≥90% DLI budget, recall | DLI p50 / p95 ms | Paired median difference, 95% CI ms |
|---:|---:|---:|---:|---:|
| 10% | 23.57 / 32.82 | 14K, 94.06% | 90.78 / 118.46 | +63.42 [53.58, 74.91] |
| 20% | 18.16 / 22.63 | 10K, 91.88% | 37.54 / 47.32 | +19.41 [17.61, 20.09] |
| 30% | 21.37 / 27.03 | 10K, 93.54% | 38.03 / 46.38 | +16.78 [15.62, 18.00] |
| 50% | 41.83 / 48.51 | 10K, 94.27% | 62.24 / 77.92 | +20.93 [17.43, 23.13] |

At equal measured 100% recall, the 80K setting scored all 60K inputs
and reranked every match. Its p50 was 412.73, 242.21, 239.76 and
396.69 ms across the four selectivities. At 30% and 50%, the ≥90%
routed points averaged 13,299 and 15,281 scores, against 18,000 and
30,000 scores for exact. The paired timing contrasts remain positive.

The selectivities were measured in ascending blocks with interleaved
arms within each block. Compare the arms within a selectivity.
Host contention and cache state can differ between blocks. This one
fixture cannot set a production threshold or establish a Qdrant
latency comparison.

The raw capture contained 1,152 timed and 384 warm-up observations.
Windows Research-Results/2026-11-27-q7-latency contains host details,
plans, observations, analysis and its checksum manifest. Raw JSONL
SHA-256 f795cc792afcff3854a159e2764e6ae635b90cc2a4db18f88402747168b1381d.
[Runner](../../native/dli/experiments/run_q7_latency.py)
