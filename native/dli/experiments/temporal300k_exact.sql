CREATE EXTENSION vector;
SET enable_indexscan=off;
SET enable_indexonlyscan=off;
SET enable_bitmapscan=off;
SET jit=off;
SET max_parallel_workers_per_gather=0;
CREATE TABLE incoming(id int PRIMARY KEY, embedding halfvec(768) NOT NULL);
CREATE TABLE queries(LIKE incoming INCLUDING ALL);
-- Keep the live relation free of ANN and btree indexes. A separate table
-- supplies ordered source IDs, which the runner validates by checkpoint.
CREATE TABLE live(id int NOT NULL, embedding halfvec(768) NOT NULL);
\copy incoming FROM 'corpus.copy' (FORMAT binary)
\copy queries FROM 'queries.copy' (FORMAT binary)
CREATE TABLE exact_results(phase text, qid int, ms float8, ids int[]);
CREATE TABLE exact_plans(phase text, plan jsonb);

CREATE PROCEDURE exact_checkpoint(phase text, expected int, reference_rows int)
LANGUAGE plpgsql AS $$
DECLARE
  q record;
  t timestamptz;
  p json;
  ids int[];
  probe halfvec;
  statement constant text := 'SELECT ARRAY(SELECT id FROM live ORDER BY embedding <=> $1, id LIMIT 30)';
BEGIN
  IF (SELECT count(*) FROM live)<>expected OR (SELECT count(DISTINCT id) FROM live)<>expected
      OR (SELECT count(*) FROM queries)<>1040 THEN
    RAISE EXCEPTION 'unexpected live or query count at %',phase;
  END IF;
  SELECT embedding INTO STRICT probe FROM queries WHERE id=1001;
  EXECUTE 'EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ' || statement INTO p USING probe;
  INSERT INTO exact_plans VALUES (phase,p);
  -- Exact execution is used for independent truth. Fixed-order latency
  -- here is diagnostic, not a paired ANN measurement.
  FOR q IN SELECT * FROM queries WHERE id>1000 OR id<=reference_rows ORDER BY id LOOP
    t := clock_timestamp();
    EXECUTE statement INTO ids USING q.embedding;
    INSERT INTO exact_results VALUES(phase,q.id,extract(epoch FROM clock_timestamp()-t)*1000,ids);
  END LOOP;
  RAISE NOTICE 'Exact checkpoint complete: %, % live rows',phase,expected;
END
$$;

CREATE PROCEDURE insert_checkpoint(start_id int, stop_id int)
LANGUAGE plpgsql AS $$
BEGIN
  INSERT INTO live SELECT * FROM incoming WHERE id BETWEEN start_id AND stop_id ORDER BY id;
  ANALYZE live;
  CALL exact_checkpoint(stop_id::text,stop_id,CASE WHEN stop_id=300000 THEN 1000 ELSE 0 END);
END
$$;

CALL insert_checkpoint(1,50000);
CALL insert_checkpoint(50001,100000);
CALL insert_checkpoint(100001,150000);
CALL insert_checkpoint(150001,200000);
CALL insert_checkpoint(200001,250000);
CALL insert_checkpoint(250001,300000);
-- Model the specified same-value upserts and deletion stream. Exact truth
-- depends on the live values and IDs; the subsequent DLI run separately
-- measures the AM and MVCC behavior of its own write path.
UPDATE live l SET embedding=s.embedding FROM incoming s WHERE l.id=s.id AND l.id BETWEEN 1 AND 128;
DELETE FROM live WHERE id BETWEEN 129 AND 256;
ANALYZE live;
CALL exact_checkpoint('post_update',299872,100);

\pset format unaligned
\pset tuples_only on
\o exact_results.jsonl
SELECT to_jsonb(r) FROM exact_results r ORDER BY phase,qid;
\o exact_plans.jsonl
SELECT to_jsonb(p) FROM exact_plans p ORDER BY phase;
\o
