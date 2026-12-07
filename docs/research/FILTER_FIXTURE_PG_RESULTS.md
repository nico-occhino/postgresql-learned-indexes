# PostgreSQL results for the shared Q7 filtering fixture

27 November 2026. The [shared fixture](shared_questions/FILTER_FIXTURE_SPEC.md) specifies
60,000 stored halfvec rows, 32 held-out queries and one seeded integer
predicate. This report covers PostgreSQL's measurements. A cross-engine
verdict requires the matching Qdrant run.

## Protocol and verification

PostgreSQL 18.6 and vector.so release
61aaee53adc02d0e6ff3a98b042320e0c72c4a025a1f5b12ceb8b9f5cdc3722e.
The 60K input, query and predicate hashes matched the shared spec.
Twelve 5K publications sealed the source rows. Exact SQL enumerated
matches with a Seq Scan, then ordered by halfvec cosine and ID. Each
approximate arm used a named DLI index scan. It materialized at most
min(budget, 60K) candidates, applied the predicate and reranked the
qualifying candidates. This comparison did not use a predicate index
or an exact fallback. A distance evaluation in reranking adds to work.

The archive has 128 exact and 1,664 routed captures, with all queries
present at each effort. The largest budget scored all 60K input vectors
and produced the same ordered filtered IDs as exact SQL in all 128
comparisons. No exact rank-30/31 boundary tie appeared in the 128 gold
lists. Every exact query inspected 60K heap tuples and scored the
matching subset.

## Work and recall

W@0.90 uses the first measured bracketing interval over mean recall
and linear interpolation in actual scored-vector work. All four
routed curves bracketed the target. The final column counts queries
that returned fewer than 30 eligible IDs at that budget.

| Selectivity | Exact scores at 100% R@30 | Routed W@0.90 | Routed R@30 at 50K | Actual routed scores at 50K | Underfilled / 32 at 50K |
|---:|---:|---:|---:|---:|---:|
| 0.1% | 60 | 50,088.11 | 90.3125% | 50,345.50 | 0 |
| 1% | 600 | 26,558.24 | 99.3750% | 50,800.84 | 0 |
| 10% | 6,000 | 12,700.75 | 99.8958% | 55,270.44 | 0 |
| 50% | 30,000 | 11,277.06 | 100% | 75,279.94 | 0 |

On this predicate distribution, the exact path uses fewer scores than
the routed arm at 0.1%, 1% and 10%, even though it reaches higher
recall than the 0.90 target. At 50%, the routed arm reaches 0.90 with
fewer evaluations than exhaustive exact scoring. This work comparison
does not capture heap traversal, candidate materialization, or cache
time. It leaves the production decision exploratory.

## Reproduce and audit

Run the module in a fresh PostgreSQL cluster on a private Unix socket.

```shell
python -m native.dli.experiments.run_shared_filter_fixture \
  /path/to/corpus.f16le /new/path/rows.jsonl
```

Raw JSON lines SHA-256
9ae947c2ad8d3deeda83f84730d4755d7b398d512f4933ef15d11db1be6d6654.
Rows, plans, numerical summary, and checksums are in Windows
Research-Results/2026-11-27-pg-q7-shared.
