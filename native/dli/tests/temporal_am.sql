CREATE TABLE temporal_heap(id int PRIMARY KEY, v halfvec(3) NOT NULL, marker int);
INSERT INTO temporal_heap
SELECT i, ARRAY[1.0,i/250.0,0.0]::float8[]::halfvec, 0 FROM generate_series(1,200) i;
CREATE INDEX temporal_idx ON temporal_heap USING dli(v dli_research.dli_halfvec_cosine_ops)
WITH(temporal=true);

CREATE FUNCTION temporal_check(wanted int) RETURNS void LANGUAGE plpgsql AS $$
DECLARE
  q halfvec := '[1,0,0]';
  statement constant text := 'SELECT id,v <=> $1 AS score FROM temporal_heap ORDER BY v <=> $1 LIMIT 400';
  capture constant text := 'SELECT array_agg(id ORDER BY id), array_agg(score) FROM ('||statement||') AS ranked';
  plan jsonb;
  expected_ids int[];
  expected_scores float8[];
  observed_ids int[];
  observed_scores float8[];
  previous_seqscan text := current_setting('enable_seqscan');
  previous_indexscan text := current_setting('enable_indexscan');
  previous_indexonlyscan text := current_setting('enable_indexonlyscan');
  previous_bitmapscan text := current_setting('enable_bitmapscan');
BEGIN
  PERFORM set_config('enable_seqscan','on',true);
  PERFORM set_config('enable_indexscan','off',true);
  PERFORM set_config('enable_indexonlyscan','off',true);
  PERFORM set_config('enable_bitmapscan','off',true);
  EXECUTE 'EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) '||statement INTO plan USING q;
  IF NOT jsonb_path_exists(plan, '$.**."Node Type" ? (@ == "Seq Scan")') OR
     jsonb_path_exists(plan, '$.**."Index Name"') THEN
    RAISE EXCEPTION 'temporal oracle did not use a sequential heap scan';
  END IF;
  EXECUTE capture INTO expected_ids,expected_scores USING q;

  PERFORM set_config('enable_seqscan','off',true);
  PERFORM set_config('enable_indexscan','on',true);
  EXECUTE 'EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) '||statement INTO plan USING q;
  IF NOT jsonb_path_exists(plan, '$.**."Index Name" ? (@ == "temporal_idx")') OR
     NOT jsonb_path_exists(plan, '$.**."Node Type" ? (@ == "Index Scan")') THEN
    RAISE EXCEPTION 'query did not use the named temporal DLI index: %', plan;
  END IF;
  EXECUTE capture INTO observed_ids,observed_scores USING q;
  IF cardinality(observed_ids) IS DISTINCT FROM wanted OR observed_ids IS DISTINCT FROM expected_ids OR
     observed_scores IS DISTINCT FROM expected_scores THEN
    RAISE EXCEPTION 'temporal index diverged from the independent heap SQL result';
  END IF;
  PERFORM set_config('enable_seqscan',previous_seqscan,true);
  PERFORM set_config('enable_indexscan',previous_indexscan,true);
  PERFORM set_config('enable_indexonlyscan',previous_indexonlyscan,true);
  PERFORM set_config('enable_bitmapscan',previous_bitmapscan,true);
END $$;

SELECT temporal_check(200);
CREATE TABLE temporal_deleted AS SELECT id,ctid AS tid FROM temporal_heap WHERE id BETWEEN 2 AND 21;
DELETE FROM temporal_heap WHERE id BETWEEN 2 AND 21;
UPDATE temporal_heap SET marker=1 WHERE id=22;
UPDATE temporal_heap SET v='[1,0.0001,0]' WHERE id=1;
BEGIN;
INSERT INTO temporal_heap VALUES (300,'[1,0,0]',0);
ROLLBACK;
SELECT temporal_check(180);
VACUUM temporal_heap;
INSERT INTO temporal_heap
SELECT i,ARRAY[1.0,i/620.0,0.03]::float8[]::halfvec,0 FROM generate_series(201,260)i;
SET dli.trace=on;
SELECT temporal_check(240);
RESET dli.trace;
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM temporal_heap h JOIN temporal_deleted d ON h.ctid=d.tid WHERE h.id>=201) THEN
    RAISE EXCEPTION 'native temporal VACUUM fixture did not reuse a heap TID';
  END IF;
END $$;
REINDEX INDEX temporal_idx;
SELECT temporal_check(240);
CHECKPOINT;
INSERT INTO temporal_heap VALUES (301,'[1,0.02,0.03]',0);
