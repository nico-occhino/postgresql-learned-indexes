CREATE FUNCTION dli_fixture_prune(regclass,bigint,bigint,integer,bytea,integer,tid[],boolean)
RETURNS bigint[] AS '$libdir/vector','dli_test_prune_postings' LANGUAGE C STRICT;

CREATE TABLE prune_heap(id int PRIMARY KEY,v halfvec(768) NOT NULL);
INSERT INTO prune_heap
SELECT id,(ARRAY[1.0,id/300.0]::float8[] || array_fill(0::float8,ARRAY[766]))::halfvec
FROM generate_series(1,200) id;
CREATE INDEX prune_idx ON prune_heap USING dli(v dli_research.dli_halfvec_cosine_ops)
WITH(lists=2,model_name='posting-a');

CREATE TABLE prune_roots AS
SELECT sha256(m.payload) AS model,
       dli_fixture_seal('prune_idx',701,0,sha256(m.payload),
             array_agg(h.ctid ORDER BY h.id),array_agg(h.v ORDER BY h.id)) AS learned,
       dli_fixture_mutable_buffer('prune_idx',702,768) AS mutable
FROM prune_heap h,lmi_research.models m WHERE h.id<=100 AND m.name='posting-a'
GROUP BY m.payload;

SELECT count(dli_fixture_append_buffer('prune_idx',r.mutable,702,h.ctid,h.v))
FROM prune_heap h,prune_roots r WHERE h.id>100;

CREATE TABLE prune_deleted AS
SELECT id,ctid AS tid FROM prune_heap WHERE id<=25 OR id BETWEEN 101 AND 125;
DELETE FROM prune_heap WHERE id IN (SELECT id FROM prune_deleted);

CREATE FUNCTION prune_once() RETURNS bigint[][] LANGUAGE SQL AS $$
SELECT ARRAY[
    dli_fixture_prune('prune_idx',r.learned,701,0,r.model,768,t.dead,false),
    dli_fixture_prune('prune_idx',r.mutable,702,0,r.model,768,t.dead,true)
]
FROM prune_roots r,(SELECT array_agg(tid) AS dead FROM prune_deleted)t;
$$;

CHECKPOINT;
DO $$
BEGIN
  -- The fixture provides the callback's dead TIDs. Serving VACUUM must
  -- supply the real callback under PostgreSQL's heap visibility rules.
  IF prune_once() IS DISTINCT FROM ARRAY[[100,75,25],[100,75,25]]::bigint[][] THEN
      RAISE EXCEPTION 'dead postings were not removed from both components';
  END IF;
  IF prune_once() IS DISTINCT FROM ARRAY[[100,75,0],[100,75,0]]::bigint[][] THEN
      RAISE EXCEPTION 'repeated pruning changed the already-pruned components';
  END IF;
END $$;
VACUUM prune_heap;

WITH added AS (
  INSERT INTO prune_heap
  SELECT id,(ARRAY[1.0,id/470.0]::float8[] || array_fill(0::float8,ARRAY[766]))::halfvec
  FROM generate_series(201,300) id RETURNING ctid,v
)
SELECT count(dli_fixture_append_buffer('prune_idx',r.mutable,702,a.ctid,a.v))
FROM added a,prune_roots r;

CREATE FUNCTION prune_check_reused_tids() RETURNS void LANGUAGE plpgsql AS $$
DECLARE
  q halfvec := (ARRAY[1.]::float8[] || array_fill(0::float8,ARRAY[767]))::halfvec;
  expected int[];
  observed int[];
  scored int;
  scores_match bool;
BEGIN
  IF NOT EXISTS (SELECT FROM prune_heap h JOIN prune_deleted d ON h.ctid=d.tid WHERE h.id>200) THEN
      RAISE EXCEPTION 'fixture must observe actual heap TID reuse after VACUUM';
  END IF;
  SELECT array_agg(id ORDER BY v <=> q,id) INTO expected FROM prune_heap;
  WITH postings AS (
    SELECT s.* FROM prune_roots r
    CROSS JOIN LATERAL dli_fixture_scores('prune_idx',701,0,r.model,r.learned,q)s
    UNION ALL
    SELECT s.* FROM prune_roots r
    CROSS JOIN LATERAL dli_fixture_score_buffer('prune_idx',r.mutable,702,q)s
  )
  SELECT count(*),array_agg(h.id ORDER BY s.score,h.id),bool_and(s.score=(h.v <=> q))
   INTO scored,observed,scores_match
  FROM postings s LEFT JOIN prune_heap h ON s.heap_tid=h.ctid;
  IF scored <> 250 OR observed IS DISTINCT FROM expected OR scores_match IS DISTINCT FROM true THEN
      RAISE EXCEPTION 'recycled heap TID was missing or retained stale distance data';
  END IF;
END $$;
SELECT prune_check_reused_tids();
