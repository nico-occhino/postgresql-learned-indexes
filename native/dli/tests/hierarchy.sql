CREATE FUNCTION dli_fixture_stage_hierarchy(regclass,bigint,bigint,bigint,integer,bigint,integer,bytea,integer,bigint,integer)
RETURNS bigint AS '$libdir/vector','dli_test_stage_hierarchy' LANGUAGE C STRICT;
CREATE FUNCTION dli_fixture_hierarchy_roots(regclass,bigint,bigint,integer)
RETURNS bigint[] AS '$libdir/vector','dli_test_hierarchy_roots' LANGUAGE C STRICT;
CREATE FUNCTION dli_fixture_hierarchy_scores(regclass,bigint,bigint,halfvec)
RETURNS TABLE(heap_tid tid, score double precision)
AS '$libdir/vector','dli_test_hierarchy_scores' LANGUAGE C STRICT;

-- 548 buckets cross a directory page boundary. The corresponding router
-- occupies more than one physical page as well.
INSERT INTO lmi_research.models VALUES
('directory-wide', decode('4c4d4931000300000300000024020000'||repeat('00',17996),'hex'));

CREATE TABLE hierarchy_roots(generation bigint PRIMARY KEY, root bigint NOT NULL);
WITH model AS (SELECT payload FROM lmi_research.models WHERE name='directory-wide'),
     posting AS (
       SELECT dli_fixture_seal('posting_idx',201,547,sha256(payload),
         array_agg(ctid ORDER BY id),array_agg(v ORDER BY id)) AS root, payload
       FROM posting_heap, model WHERE id<=12 GROUP BY payload
     )
INSERT INTO hierarchy_roots
SELECT 1,dli_fixture_stage_hierarchy('posting_idx',1,0,0,768,201,0,payload,547,root,548)
FROM posting;

INSERT INTO hierarchy_roots
SELECT 2,dli_fixture_stage_hierarchy('posting_idx',2,h.root,1,768,r.component,2,m.payload,r.bucket,r.root,2)
FROM hierarchy_roots h, posting_roots r, lmi_research.models m
WHERE h.generation=1 AND r.level=2 AND m.name='posting-b';

CREATE FUNCTION hierarchy_check(g bigint) RETURNS void LANGUAGE plpgsql AS $$
DECLARE
  q halfvec := (ARRAY[1.]::float8[] || array_fill(0::float8, ARRAY[767]))::halfvec;
  expected int[];
  observed int[];
  correct_scores bool;
BEGIN
  SELECT array_agg(id ORDER BY v <=> q,id) INTO STRICT expected FROM posting_heap;
  SELECT array_agg(h.id ORDER BY s.score,h.id), bool_and(s.score = (h.v <=> q))
    INTO observed,correct_scores
  FROM hierarchy_roots r
  CROSS JOIN LATERAL dli_fixture_hierarchy_scores('posting_idx',r.root,g,q) s
  JOIN posting_heap h ON h.ctid=s.heap_tid WHERE r.generation=g;
  IF observed IS DISTINCT FROM expected OR correct_scores IS DISTINCT FROM true THEN
    RAISE EXCEPTION 'two-level hierarchy did not reproduce the visible heap scores';
  END IF;
END $$;

SELECT hierarchy_check(2);
CHECKPOINT;

-- Replace the shallower level. The deeper model, directory and posting
-- roots carry over from the previous generation.
WITH model AS (SELECT payload FROM lmi_research.models WHERE name='posting-a')
INSERT INTO hierarchy_roots
SELECT 3,dli_fixture_stage_hierarchy('posting_idx',3,h.root,2,768,r.component,0,m.payload,r.bucket,r.root,2)
FROM hierarchy_roots h, posting_roots r, model m
WHERE h.generation=2 AND r.level=1;
SELECT hierarchy_check(2);
SELECT hierarchy_check(3);

CREATE FUNCTION hierarchy_check_reuse() RETURNS void LANGUAGE plpgsql AS $$
DECLARE
  previous bigint[];
  current bigint[];
BEGIN
  SELECT dli_fixture_hierarchy_roots('posting_idx',root,2,768) INTO STRICT previous
  FROM hierarchy_roots WHERE generation=2;
  SELECT dli_fixture_hierarchy_roots('posting_idx',root,3,768) INTO STRICT current
  FROM hierarchy_roots WHERE generation=3;
  IF cardinality(current) <> 8 OR cardinality(previous) <> 8 OR
     current[1:4] = previous[1:4] OR current[5:8] IS DISTINCT FROM previous[5:8] THEN
    RAISE EXCEPTION 'selective hierarchy replacement rewrote an untouched level';
  END IF;
END $$;

SELECT hierarchy_check_reuse();

DO $$
DECLARE current_root bigint := (SELECT root FROM hierarchy_roots WHERE generation=3);
BEGIN
  BEGIN
    PERFORM dli_fixture_hierarchy_roots('posting_idx',current_root,2,768);
    RAISE EXCEPTION 'incorrect generation was accepted';
  EXCEPTION WHEN index_corrupted THEN NULL;
  END;
  BEGIN
    PERFORM dli_fixture_hierarchy_roots('posting_idx',current_root,3,767);
    RAISE EXCEPTION 'incorrect dimensionality was accepted';
  EXCEPTION WHEN index_corrupted THEN NULL;
  END;
END $$;

CREATE FUNCTION dli_fixture_selected_hierarchy(regclass,regclass,integer) RETURNS bigint
AS '$libdir/vector','dli_test_selected_hierarchy' LANGUAGE C STRICT;
CREATE TABLE hierarchy_selector(index_oid oid PRIMARY KEY, generation bigint NOT NULL, root bigint NOT NULL);
INSERT INTO hierarchy_selector
SELECT 'posting_idx'::regclass,generation,root FROM hierarchy_roots WHERE generation=3;

CREATE FUNCTION hierarchy_check_selected(wanted bigint) RETURNS void LANGUAGE plpgsql AS $$
DECLARE observed bigint;
BEGIN
  observed := dli_fixture_selected_hierarchy('posting_idx','hierarchy_selector',768);
  IF observed <> wanted THEN
    RAISE EXCEPTION 'expected selected generation %, actual %', wanted, observed;
  END IF;
  PERFORM hierarchy_check(wanted);
END $$;

CREATE FUNCTION hierarchy_prepare_next() RETURNS bigint LANGUAGE plpgsql AS $$
DECLARE staged bigint;
BEGIN
  -- Sealing acquires the exclusive index lock and retains it through commit
  -- or abort. The catalog update is the generation publication boundary.
  WITH model AS (SELECT payload FROM lmi_research.models WHERE name='posting-b'),
       new_posting AS (
         SELECT dli_fixture_seal('posting_idx',204,1,sha256(payload),
             array_agg(ctid ORDER BY id),array_agg(v ORDER BY id)) AS root,payload
         FROM posting_heap, model WHERE id>12 GROUP BY payload
       )
  INSERT INTO hierarchy_roots
  SELECT 4,dli_fixture_stage_hierarchy('posting_idx',4,h.root,3,768,204,2,p.payload,1,p.root,2)
  FROM hierarchy_roots h, new_posting p WHERE h.generation=3
  RETURNING root INTO STRICT staged;
  UPDATE hierarchy_selector SET generation=4,root=staged;
  RETURN staged;
END $$;

SELECT hierarchy_check_selected(3);
BEGIN;
SELECT hierarchy_prepare_next();
SELECT hierarchy_check_selected(4);
ROLLBACK;
SELECT hierarchy_check_selected(3);

CREATE FUNCTION dli_fixture_routed_hierarchy_scores(regclass,bigint,bigint,halfvec,integer,bigint,boolean,boolean)
RETURNS TABLE(heap_tid tid, score double precision)
AS '$libdir/vector','dli_test_routed_hierarchy_scores' LANGUAGE C STRICT;

CREATE FUNCTION hierarchy_check_route(g bigint) RETURNS void LANGUAGE plpgsql AS $$
DECLARE
  q halfvec := (ARRAY[1.]::float8[] || array_fill(0::float8, ARRAY[767]))::halfvec;
  root_block bigint := (SELECT root FROM hierarchy_roots WHERE generation=g);
  expected int[];
  observed int[];
  correct_scores bool;
BEGIN
  -- Equal logits put an occupied bucket of the deep two-bucket level ahead
  -- of the shallow level. One budget unit selects the entire 12-row bucket.
  SELECT array_agg(id ORDER BY v <=> q,id) INTO expected FROM posting_heap WHERE id>12;
  SELECT array_agg(h.id ORDER BY s.score,h.id),bool_and(s.score=(h.v <=> q))
  INTO observed,correct_scores
  FROM dli_fixture_routed_hierarchy_scores('posting_idx',root_block,g,q,2,1,false,false) s
  JOIN posting_heap h ON h.ctid=s.heap_tid;
  IF observed IS DISTINCT FROM expected OR correct_scores IS DISTINCT FROM true THEN
    RAISE EXCEPTION 'narrow hierarchy route did not select the expected complete bucket';
  END IF;

  SELECT array_agg(id ORDER BY v <=> q,id) INTO expected FROM posting_heap;
  SELECT array_agg(h.id ORDER BY s.score,h.id),bool_and(s.score=(h.v <=> q))
  INTO observed,correct_scores
  FROM dli_fixture_routed_hierarchy_scores('posting_idx',root_block,g,q,2,1,false,true) s
  JOIN posting_heap h ON h.ctid=s.heap_tid;
  IF observed IS DISTINCT FROM expected OR correct_scores IS DISTINCT FROM true THEN
    RAISE EXCEPTION 'exhaustive hierarchy route diverged from heap SQL';
  END IF;
END $$;

SELECT hierarchy_check_route(2);
SELECT hierarchy_check_route(3);

-- Replace the deeper posting component while keeping its original router.
-- This model fits in one page; capture the physical bytes before staging.
CHECKPOINT;
CREATE TABLE hierarchy_reused_model AS
SELECT pg_relation_size('posting_idx') AS before_bytes, r.roots[8] AS model_root,
       sha256(pg_read_binary_file(pg_relation_filepath('posting_idx'),r.roots[8]*8192,8192)) AS model_page_digest
FROM hierarchy_roots h, LATERAL (
  SELECT dli_fixture_hierarchy_roots('posting_idx',h.root,3,768) AS roots
) r WHERE h.generation=3;

WITH model AS (SELECT payload FROM lmi_research.models WHERE name='posting-b'),
     posting AS (
       SELECT dli_fixture_seal('posting_idx',603,1,sha256(payload),
          array_agg(ctid ORDER BY id),array_agg(v ORDER BY id)) AS root
       FROM posting_heap,model WHERE id>12 GROUP BY payload
     )
INSERT INTO hierarchy_roots
SELECT 6,dli_fixture_stage_hierarchy('posting_idx',6,h.root,3,768,603,2,''::bytea,1,p.root,2)
FROM hierarchy_roots h,posting p WHERE h.generation=3;

CREATE FUNCTION hierarchy_check_model_reuse() RETURNS void LANGUAGE plpgsql AS $$
DECLARE
  before_roots bigint[];
  after_roots bigint[];
  original hierarchy_reused_model%ROWTYPE;
BEGIN
  SELECT dli_fixture_hierarchy_roots('posting_idx',root,3,768) INTO STRICT before_roots
  FROM hierarchy_roots WHERE generation=3;
  SELECT dli_fixture_hierarchy_roots('posting_idx',root,6,768) INTO STRICT after_roots
  FROM hierarchy_roots WHERE generation=6;
  SELECT * INTO STRICT original FROM hierarchy_reused_model;
  IF before_roots[1:4] IS DISTINCT FROM after_roots[1:4] OR
     after_roots[6:7] = before_roots[6:7] OR
     after_roots[8] IS DISTINCT FROM original.model_root OR
     sha256(pg_read_binary_file(pg_relation_filepath('posting_idx'),after_roots[8]*8192,8192))
         IS DISTINCT FROM original.model_page_digest
  THEN
    RAISE EXCEPTION 'occupied-level replacement changed its router or the untouched level';
  END IF;
END $$;

DO $$
BEGIN
  -- Three posting pages, one level directory, and one hierarchy page.
  IF pg_relation_size('posting_idx')-(SELECT before_bytes FROM hierarchy_reused_model) <> 5*8192 THEN
    RAISE EXCEPTION 'unexpected physical writes in occupied-level model reuse';
  END IF;
END $$;
SELECT hierarchy_check(6);
SELECT hierarchy_check_model_reuse();
