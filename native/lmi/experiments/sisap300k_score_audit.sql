-- SQL may return different IDs or orders for exactly equal distances.
-- Re-score only differing positions using the original stored datum.
\if :{?all_buckets}
\else
\set all_buckets 548
\endif
CREATE TEMP TABLE score_audit AS
SELECT e.qid, position, a.id AS exact_id, b.id AS lmi_id,
       a.embedding <=> q.embedding AS exact_distance,
       b.embedding <=> q.embedding AS lmi_distance,
       encode(float8send(a.embedding <=> q.embedding),'hex') AS exact_bits,
       encode(float8send(b.embedding <=> q.embedding),'hex') AS lmi_bits
FROM observations e JOIN observations l ON l.qid=e.qid AND l.method='lmi' AND l.effort=:all_buckets
JOIN queries q ON q.id=e.qid
CROSS JOIN LATERAL generate_subscripts(e.ids,1) AS positions(position)
JOIN exact_corpus a ON a.id=e.ids[position]
JOIN exact_corpus b ON b.id=l.ids[position]
WHERE e.method='exact' AND a.id<>b.id;

\copy (SELECT * FROM score_audit ORDER BY qid,position) TO 'score_audit.csv' CSV HEADER
