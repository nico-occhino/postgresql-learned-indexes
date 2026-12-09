# Bounded DLI candidates with explicit filtered reranking

Use a materialized candidate step with a fixed budget and cap. The
named DLI scan orders the candidates it found. The outer query applies
the residual filter and orders qualifying candidates by the same
stored-halfvec cosine distance, then by ID. A later bucket can contain
a closer qualifying row, so expansion after emission would violate the
ordering claimed by one native index stream.

```sql
WITH candidates AS MATERIALIZED (
  SELECT id, category, embedding
  FROM live
  ORDER BY embedding <=> $1::halfvec
  LIMIT $2
)
SELECT id
FROM candidates
WHERE category = $3
ORDER BY embedding <=> $1::halfvec, id
LIMIT 30;
```

The statement uses one snapshot. Recall still depends on whether
the exact filtered neighbors entered the candidate set. As a separate
arm, an exact fallback on underfill can run a sequential reference
search. Account for all DLI, rerank and exact work under that policy.

Compare exact filtered SQL, the existing forced DLI path, materialized
candidate reranking, and fallback on deterministic hash predicates
and vector-neighborhood predicates near 10%, 1% and 0.1% selectivity.
Record recall, coverage, underfill relative to min(k, eligible rows),
vectors scored, rerank rows, query plans and fallback work. Exercise
unprepared, custom and generic plans across budgets. Verify SQL
ordering and snapshot visibility. In a separately paired storage
fixture, test drained-buffer page reuse at a larger size and record
active, protected, reusable and unclassified blocks plus physical
bytes and generated WAL. Keep frozen R3 SQL and its timings separate.

[Planner milestone](DLI_PLANNER_MILESTONE.md) · [Recycling evidence](DLI_DRAINED_BUFFER_REUSE.md)

## Bounded results, 26 November 2026

The release fixture used 60,000 stored halfvec(768) rows and four held-out
queries. It evaluated two budgets, 3,500 and 20,000, two predicate
families and three selectivities. All 96 query captures used a named
DLI scan. Materialized outputs always matched explicit SQL ordering.
The 46 underfilled cases reran an exact fallback and matched the
sequential reference IDs. The fallback plan verified its actual
eligible row count, added on top of the DLI scoring work.

For independent hash predicates at 20K nominal budget, mean Recall@30
at 1% selectivity was 87.50% for the existing ordered scan and 8.33%
after a cap of 300 unfiltered candidates. The cap left 27.5 of 30
requested results missing on average. At 0.1% the ordered scan reached
45.00%, and the materialized arm reached 0.83% before fallback. Candidate
work at that budget averaged 18,769 vector scores across the four
queries. The fixed cap satisfies ordering but is unsuitable as a default
for selective filters in this fixture. A custom prepared plan switched
from the named DLI scan to sequential search at 200K. A generic plan
retained the previously planned DLI scan. These observations are bounded
and do not justify promoting a filtered query policy.

The first loading attempt used the two-column binary stream after
creating a three-column table and failed before ingesting vectors. The
verified run adds the rank column after loading and uses exact SQL to
assign neighborhood labels. The report retains the failed attempt's log.

## Paired drained-buffer check at 150K

Both arms used identical data and 30 publications with sealed posting
reuse. The treatment also enabled drained-buffer posting-chain reuse.
The same three named exhaustive queries matched the sequential ordered
top 30 in both arms. This check did not enable anchor or metadata reuse.

| Measure | Sealed reuse only | With drained-buffer reuse |
|---|---:|---:|
| Physical blocks | 73,386 | 53,386 |
| Physical bytes | 601,178,112 | 437,338,112 |
| Active posting blocks | 30,042 | 30,042 |
| Protected fallback blocks | 1,002 | 1,002 |
| Unclassified blocks | 29,186 | 186 |
| Drained pages reused | 0 | 20,000 |
| Compaction WAL bytes | 1,415,037,504 | 1,415,096,792 |

The index shrank 27.25% in this paired replay, with an increase of
59,288 bytes in recorded compaction WAL. No large-scale concurrency,
crash equivalence or production latency follows from this storage check.
The archived JSON and raw logs are under the WSL research-admin
campaign 2026-11-26-pg-engineering-gate.
