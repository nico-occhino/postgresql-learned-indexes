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
