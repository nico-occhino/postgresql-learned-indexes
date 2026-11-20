CREATE EXTENSION vector;
CREATE EXTENSION lmi VERSION '0.4';
CREATE EXTENSION dli;
\copy lmi_research.models FROM 'model.csv' CSV
CREATE TABLE dli_corpus(id int PRIMARY KEY, embedding halfvec(768) NOT NULL);
CREATE TABLE suffix(id int PRIMARY KEY, embedding halfvec(768) NOT NULL);
CREATE TABLE queries(id int PRIMARY KEY, embedding halfvec(768) NOT NULL);
\copy dli_corpus FROM 'base.copy' (FORMAT binary)
\copy suffix FROM 'append.copy' (FORMAT binary)
\copy queries FROM 'queries.copy' (FORMAT binary)
SET jit=off;
SET track_io_timing=on;
SET max_parallel_workers_per_gather=0;
SET max_parallel_maintenance_workers=0;
SET maintenance_work_mem=:'build_mem';
SET work_mem=:'query_mem';
SET lmi.cache_model=off;

CREATE TABLE observations(phase text, method text, effort int, cache text, qid int, ms float8, ids int[]);
CREATE TABLE plans(phase text, method text, effort int, cache text, plan jsonb);
CREATE TABLE events(operation text, ms float8, wal_bytes numeric, heap_bytes bigint,
                    index_bytes bigint, backend_peak_rss_kib int);
CREATE TABLE audits(phase text, ids int[]);

CREATE PROCEDURE step(operation text, command text)
LANGUAGE plpgsql AS $$
DECLARE started timestamptz := clock_timestamp(); lsn pg_lsn := pg_current_wal_insert_lsn();
BEGIN
  RAISE NOTICE 'DLI_FULL_STEP begin %',operation;
  EXECUTE command;
  INSERT INTO events SELECT operation,extract(epoch FROM clock_timestamp()-started)*1000,
    pg_wal_lsn_diff(pg_current_wal_insert_lsn(),lsn),pg_relation_size('dli_corpus'),
    pg_relation_size('full_dli_idx'),
    (regexp_match(pg_read_file('/proc/self/status'), 'VmHWM:\s+(\d+)'))[1]::int;
  RAISE NOTICE 'DLI_FULL_STEP done %',operation;
END
$$;

CREATE PROCEDURE measure(phase text, method text, effort int, cache_mode text)
LANGUAGE plpgsql AS $$
DECLARE
  q record; started timestamptz; result int[]; p json; probe halfvec;
  stmt constant text := 'SELECT ARRAY(SELECT id FROM dli_corpus ORDER BY embedding <=> $1 LIMIT 30)';
BEGIN
  RAISE NOTICE 'DLI_FULL_POINT % % % %',phase,method,effort,cache_mode;
  -- Set both sides of the planner switch on each call. The exact reference
  -- scans the live heap in the same quiescent database as the ANN probes.
  PERFORM set_config('enable_seqscan',CASE WHEN method='exact' THEN 'on' ELSE 'off' END,true);
  PERFORM set_config('enable_indexscan',CASE WHEN method='exact' THEN 'off' ELSE 'on' END,true);
  PERFORM set_config('enable_indexonlyscan','off',true);
  PERFORM set_config('enable_bitmapscan','off',true);
  PERFORM set_config('lmi.cache_model',cache_mode,true);
  IF method='dli' THEN PERFORM set_config('dli.probes',effort::text,true); END IF;
  SELECT embedding INTO STRICT probe FROM queries WHERE id=21;
  IF effort=3162 THEN
    RAISE NOTICE 'DLI_FULL_AUDIT %',phase;
    PERFORM set_config('dli.trace','on',true);
  END IF;
  EXECUTE 'EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ' || stmt INTO p USING probe;
  PERFORM set_config('dli.trace','off',true);
  INSERT INTO plans VALUES(phase,method,effort,cache_mode,p);
  IF effort=3162 THEN
    -- The all-bucket route is a correctness audit on the first validation
    -- query. It is outside the timed sweep and excluded from performance.
    EXECUTE stmt INTO result USING probe;
    INSERT INTO audits VALUES(phase,result);
    RETURN;
  END IF;
  FOR q IN SELECT * FROM queries ORDER BY id LOOP
    started := clock_timestamp();
    EXECUTE stmt INTO result USING q.embedding;
    IF q.id>20 THEN
      INSERT INTO observations VALUES(phase,method,effort,cache_mode,q.id,
        extract(epoch FROM clock_timestamp()-started)*1000,result);
    END IF;
  END LOOP;
END
$$;

CREATE PROCEDURE measure_phase(phase text, expected_rows int)
LANGUAGE plpgsql AS $$
DECLARE n int; first_id int; last_id int; effort int;
BEGIN
  SELECT count(*),min(id),max(id) INTO n,first_id,last_id FROM dli_corpus;
  IF n<>expected_rows OR first_id<>1 OR last_id<>expected_rows OR (SELECT count(*) FROM queries)<>140 THEN
    RAISE EXCEPTION 'unexpected ID cohort at checkpoint %',phase;
  END IF;
  CALL measure(phase,'exact',0,'off');
  FOREACH effort IN ARRAY ARRAY[16,64,256] LOOP
    CALL measure(phase,'dli',effort,'off');
    CALL measure(phase,'dli',effort,'on');
  END LOOP;
  CALL measure(phase,'dli',3162,'off');
END
$$;

ANALYZE dli_corpus;
CALL step('build',format(
  'CREATE INDEX full_dli_idx ON dli_corpus USING dli(embedding dli_research.dli_halfvec_cosine_ops) WITH(lists=3162,model_name=%L,model_sha256=%L)',
  'qdrant-accepted-10m', :'pin'));
CALL measure_phase('bootstrap',:base_rows);

-- Cache one decoded model per backend while appending to the reserved list.
-- The cache off/on controls below time the same queries and verify equal IDs.
SET lmi.cache_model=on;
CALL step('append_bulk',format(
  'INSERT INTO dli_corpus SELECT id + %s, embedding FROM suffix ORDER BY id',
  :base_rows));
SET lmi.cache_model=off;
ANALYZE dli_corpus;
CALL measure_phase('buffered',:total_rows);
CALL step('reindex','REINDEX INDEX full_dli_idx');
CALL measure_phase('drained',:total_rows);

\pset format unaligned
\pset tuples_only on
\o observations.jsonl
SELECT to_jsonb(o) FROM observations o ORDER BY phase,method,effort,cache,qid;
\o plans.jsonl
SELECT to_jsonb(p) FROM plans p ORDER BY phase,method,effort,cache;
\o events.jsonl
SELECT to_jsonb(e) FROM events e;
\o audits.jsonl
SELECT to_jsonb(a) FROM audits a ORDER BY phase;
\o
