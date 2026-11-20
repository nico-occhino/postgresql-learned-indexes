CREATE FUNCTION dli_fixture_mutable_buffer(regclass,bigint,integer) RETURNS bigint
AS '$libdir/vector','dli_test_mutable_buffer' LANGUAGE C STRICT;
CREATE FUNCTION dli_fixture_append_buffer(regclass,bigint,bigint,tid,halfvec) RETURNS void
AS '$libdir/vector','dli_test_append_buffer' LANGUAGE C STRICT;
CREATE FUNCTION dli_fixture_score_buffer(regclass,bigint,bigint,halfvec)
RETURNS TABLE(heap_tid tid, score double precision)
AS '$libdir/vector','dli_test_score_buffer' LANGUAGE C STRICT;

CREATE TABLE mutable_heap(id int PRIMARY KEY,v halfvec(768) NOT NULL);
CREATE INDEX mutable_idx ON mutable_heap USING dli(v dli_research.dli_halfvec_cosine_ops)
WITH(lists=2,model_name='posting-a');
CREATE TABLE mutable_root AS SELECT dli_fixture_mutable_buffer('mutable_idx',301,768) AS root;

CREATE FUNCTION mutable_append(first_id int, last_id int) RETURNS void LANGUAGE plpgsql AS $$
DECLARE appended bigint;
BEGIN
  WITH written AS (
    INSERT INTO mutable_heap
    SELECT id, (ARRAY[1.0,id/1000.0]::float8[] || array_fill(0::float8,ARRAY[766]))::halfvec
    FROM generate_series(first_id,last_id) id RETURNING ctid,v
  )
  SELECT count(dli_fixture_append_buffer('mutable_idx',(SELECT root FROM mutable_root),301,s.ctid,s.v))
  INTO appended FROM written s;
  IF appended <> last_id-first_id+1 THEN
    RAISE EXCEPTION 'invalid mutable append count %',appended;
  END IF;
END $$;

CREATE FUNCTION mutable_check(visible int, physical int) RETURNS void LANGUAGE plpgsql AS $$
DECLARE
  q halfvec := (ARRAY[1.]::float8[] || array_fill(0::float8,ARRAY[767]))::halfvec;
  root_block bigint := (SELECT root FROM mutable_root);
  expected int[];
  observed int[];
  count_physical int;
  correct_scores bool;
BEGIN
  SELECT array_agg(id ORDER BY v <=> q,id) INTO expected FROM mutable_heap;
  SELECT count(*),array_agg(h.id ORDER BY s.score,h.id) FILTER (WHERE h.id IS NOT NULL),
         coalesce(bool_and(s.score=(h.v <=> q)),true)
  INTO count_physical,observed,correct_scores
  FROM dli_fixture_score_buffer('mutable_idx',root_block,301,q) s
  LEFT JOIN mutable_heap h ON h.ctid=s.heap_tid;
  IF count_physical <> physical OR coalesce(cardinality(observed),0) <> visible
    OR observed IS DISTINCT FROM expected OR NOT correct_scores THEN
    RAISE EXCEPTION 'wrong mutable buffer results, expected % physical / % visible, got % / %',
      physical,visible,count_physical,cardinality(observed);
  END IF;
END $$;

SELECT mutable_check(0,0);
SELECT mutable_append(1,20);
SELECT mutable_check(20,20);
BEGIN;
SELECT mutable_append(1000,1000);
ROLLBACK;
SELECT mutable_check(20,21);
