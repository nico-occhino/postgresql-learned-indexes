CREATE EXTENSION vector;
\if :use_lmi
CREATE EXTENSION lmi VERSION '0.4';
\endif
SET max_parallel_maintenance_workers=0;
SET max_parallel_workers_per_gather=0;
SET maintenance_work_mem='1536MB';
SET work_mem='96MB';
SET track_io_timing=on;
SET jit=off;
SET hnsw.iterative_scan=off;
SET ivfflat.iterative_scan=off;
SET lmi.cache_model=on;

CREATE TABLE incoming(id int PRIMARY KEY, embedding halfvec(768) NOT NULL);
CREATE TABLE queries(LIKE incoming INCLUDING ALL);
CREATE TABLE warmup(LIKE incoming INCLUDING ALL);
CREATE TABLE live(LIKE incoming INCLUDING ALL);
\copy incoming FROM 'corpus.copy' (FORMAT binary)
\copy queries FROM 'queries.copy' (FORMAT binary)
\copy warmup FROM 'warmup.copy' (FORMAT binary)
\if :use_lmi
\copy lmi_research.models FROM 'model.csv' CSV
\endif
CREATE TABLE control_results(phase text, effort int, qid int, ms float8, ids int[]);
CREATE TABLE control_plans(phase text, effort int, plan jsonb);
CREATE TABLE control_events(phase text, operation text, ms float8, wal_bytes numeric,
                            heap_bytes bigint, ann_bytes bigint);

CREATE PROCEDURE control_step(phase text, operation text, ddl text)
LANGUAGE plpgsql AS $$
DECLARE t timestamptz; lsn pg_lsn;
BEGIN
  RAISE NOTICE 'Control start % %',phase,operation;
  t := clock_timestamp();
  lsn := pg_current_wal_insert_lsn();
  EXECUTE ddl;
  INSERT INTO control_events SELECT phase,operation,extract(epoch FROM clock_timestamp()-t)*1000,
    pg_wal_lsn_diff(pg_current_wal_insert_lsn(),lsn),pg_relation_size('live'),
    pg_relation_size(to_regclass('control_idx'));
END
$$;

CREATE PROCEDURE control_checkpoint(phase text, expected int, method text)
LANGUAGE plpgsql AS $$
DECLARE
  effort int;
  settings int[];
  reference_queries int;
  q record;
  t timestamptz;
  probe halfvec;
  p json;
  plan_name text;
  ids int[];
  statement constant text := 'SELECT ARRAY(SELECT id FROM live ORDER BY embedding <=> $1 LIMIT 30)';
BEGIN
  IF (SELECT count(*) FROM live)<>expected THEN
    RAISE EXCEPTION 'unexpected live count at %',phase;
  END IF;
  -- An exact, static match of the entire relation guards the measurement.
  IF EXISTS (SELECT 1 FROM live l JOIN incoming s USING(id) WHERE l.embedding<>s.embedding)
      OR EXISTS (SELECT 1 FROM live WHERE id>CASE WHEN phase='post_update' THEN 300000 ELSE expected END)
      OR (phase='post_update' AND EXISTS(SELECT 1 FROM live WHERE id BETWEEN 129 AND 256)) THEN
    RAISE EXCEPTION 'wrong live values or IDs at %',phase;
  END IF;
  reference_queries := CASE WHEN phase='300000' THEN 1000 WHEN phase='post_update' THEN 100 ELSE 0 END;
  settings := CASE method WHEN 'ivfflat' THEN ARRAY[4,16,64]
                          WHEN 'hnsw' THEN ARRAY[40,100,200]
                          WHEN 'lmi' THEN ARRAY[8,32,128]
                          ELSE NULL END;
  IF settings IS NULL THEN RAISE EXCEPTION 'unsupported method %',method; END IF;
  SELECT embedding INTO STRICT probe FROM queries WHERE id=1001;
  PERFORM set_config('enable_seqscan','off',true);
  FOREACH effort IN ARRAY settings LOOP
    PERFORM set_config(CASE method WHEN 'ivfflat' THEN 'ivfflat.probes'
                                 WHEN 'hnsw' THEN 'hnsw.ef_search' ELSE 'lmi.probes' END,
                       effort::text,true);
    EXECUTE 'EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ' || statement INTO p USING probe;
    plan_name := jsonb_path_query_first(p::jsonb, '$.**."Index Name"') #>> '{}';
    IF plan_name IS DISTINCT FROM 'control_idx' THEN
        RAISE EXCEPTION 'unexpected timed plan for %/%: %',method,effort,p;
    END IF;
    INSERT INTO control_plans VALUES(phase,effort,p);
    -- Five separate warm-up query rows, disjoint from both timed panels.
    FOR q IN SELECT * FROM warmup ORDER BY id LOOP
      EXECUTE statement INTO ids USING q.embedding;
    END LOOP;
    FOR q IN SELECT * FROM queries WHERE id BETWEEN 1001 AND 1040 OR id<=reference_queries ORDER BY id LOOP
      t := clock_timestamp();
      EXECUTE statement INTO ids USING q.embedding;
      INSERT INTO control_results VALUES(phase,effort,q.id,extract(epoch FROM clock_timestamp()-t)*1000,ids);
    END LOOP;
  END LOOP;
  RAISE NOTICE 'Control checkpoint complete: % %',method,phase;
END
$$;

CALL control_step('50000','insert','INSERT INTO live SELECT * FROM incoming WHERE id<=50000 ORDER BY id');
SELECT CASE :'method'
  WHEN 'ivfflat' THEN 'CREATE INDEX control_idx ON live USING ivfflat(embedding halfvec_cosine_ops) WITH(lists=548)'
  WHEN 'hnsw' THEN 'CREATE INDEX control_idx ON live USING hnsw(embedding halfvec_cosine_ops) WITH(m=16,ef_construction=128)'
  WHEN 'lmi' THEN format(
    'CREATE INDEX control_idx ON live USING lmi(embedding lmi_research.lmi_halfvec_cosine_ops) WITH(lists=548,model_name=%L,model_sha256=%L)',
    'qdrant-v3-300k','f6bb94054ca77bb5c460a355bcbcbfb2a0f3c52bcaba6ee754a057db08379d38')
  ELSE NULL END AS index_ddl \gset
CALL control_step('50000','initial_build',:'index_ddl');
ANALYZE live;
CALL control_checkpoint('50000',50000,:'method');

CREATE PROCEDURE next_control_checkpoint(n int, method text)
LANGUAGE plpgsql AS $$
BEGIN
  CALL control_step(n::text,'insert',format(
      'INSERT INTO live SELECT * FROM incoming WHERE id>%s AND id<=%s ORDER BY id',n-50000,n));
  ANALYZE live;
  CALL control_checkpoint(n::text,n,method);
END
$$;
CALL next_control_checkpoint(100000,:'method');
CALL next_control_checkpoint(150000,:'method');
CALL next_control_checkpoint(200000,:'method');
CALL next_control_checkpoint(250000,:'method');
CALL next_control_checkpoint(300000,:'method');
CALL control_step('post_update','same_value_update',
    'UPDATE live l SET embedding=s.embedding FROM incoming s WHERE l.id=s.id AND l.id BETWEEN 1 AND 128');
CALL control_step('post_update','delete','DELETE FROM live WHERE id BETWEEN 129 AND 256');
ANALYZE live;
CALL control_checkpoint('post_update',299872,:'method');

\pset format unaligned
\pset tuples_only on
\o control_results.jsonl
SELECT to_jsonb(r) FROM control_results r ORDER BY phase,effort,qid;
\o control_plans.jsonl
SELECT to_jsonb(p) FROM control_plans p ORDER BY phase,effort;
\o control_events.jsonl
SELECT to_jsonb(e) FROM control_events e;
\o
