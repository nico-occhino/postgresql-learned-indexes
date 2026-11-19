-- Evaluate exact result membership with the same scalar C logits as the AM,
-- outside all timings. SQL l2_normalize runs before widening a halfvec.
\if :{?router_name}
\else
\set router_name qdrant-v3-300k
\endif
CREATE TEMP TABLE neighbor_buckets AS
WITH exact_ids AS (
    SELECT DISTINCT unnest(ids) AS id FROM observations WHERE method='exact'
)
SELECT c.id,
       (SELECT ord - 1
        FROM unnest(lmi_research.router_logits(m.payload, l2_normalize(c.embedding)::vector))
             WITH ORDINALITY AS scores(logit, ord)
        ORDER BY logit DESC, ord
        LIMIT 1) AS bucket
FROM exact_ids e JOIN exact_corpus c USING (id)
CROSS JOIN lmi_research.models m WHERE m.name=:'router_name';

CREATE TEMP TABLE query_buckets AS
SELECT q.id AS qid,
       (SELECT array_agg((ord - 1)::int ORDER BY logit DESC, ord)
        FROM unnest(lmi_research.router_logits(m.payload, l2_normalize(q.embedding)::vector))
             WITH ORDINALITY AS scores(logit, ord)) AS buckets
FROM queries q CROSS JOIN lmi_research.models m WHERE m.name=:'router_name' AND q.id > 20;

\copy (SELECT * FROM neighbor_buckets ORDER BY id) TO 'neighbor_buckets.csv' CSV HEADER
\copy (SELECT * FROM query_buckets ORDER BY qid) TO 'query_buckets.csv' CSV HEADER
