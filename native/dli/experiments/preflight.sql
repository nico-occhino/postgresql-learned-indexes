CREATE EXTENSION vector;
CREATE EXTENSION lmi VERSION '0.4';
CREATE EXTENSION dli;
\copy lmi_research.models FROM 'model.csv' CSV
CREATE TABLE incoming(id int PRIMARY KEY, embedding halfvec(768) NOT NULL);
CREATE TABLE queries(LIKE incoming INCLUDING ALL);
\copy incoming FROM 'corpus.copy' (FORMAT binary)
\copy queries FROM 'queries.copy' (FORMAT binary)

SET jit=off;
SET track_io_timing=on;
SET max_parallel_workers_per_gather=0;
SET max_parallel_maintenance_workers=0;
SET maintenance_work_mem='768MB';
SET work_mem='64MB';
SET lmi.cache_model=off;

CREATE TABLE exact_rows(LIKE incoming INCLUDING ALL);
CREATE TABLE ivfflat_rows(LIKE incoming INCLUDING ALL);
CREATE TABLE hnsw_rows(LIKE incoming INCLUDING ALL);
CREATE TABLE lmi_rows(LIKE incoming INCLUDING ALL);
CREATE TABLE dli_rows(LIKE incoming INCLUDING ALL);
CREATE TABLE observations(phase text, method text, effort int, qid int, ms float8, ids int[]);
CREATE TABLE plans(phase text, method text, effort int, plan json);
CREATE TABLE events(phase text, method text, operation text, ms float8, wal_bytes numeric,
                    heap_bytes bigint, index_bytes bigint);

-- One ordered input stream feeds the independent exact and ANN relations.
CREATE PROCEDURE apply_batch(phase text, first_id int, last_id int)
LANGUAGE plpgsql AS $$
DECLARE meth text; tab text; t timestamptz; lsn pg_lsn;
BEGIN
  FOREACH meth IN ARRAY ARRAY['exact','ivfflat','hnsw','lmi','dli'] LOOP
    tab := meth || '_rows';
    t := clock_timestamp();
    lsn := pg_current_wal_insert_lsn();
    EXECUTE format('INSERT INTO %I SELECT * FROM incoming WHERE id BETWEEN $1 AND $2 ORDER BY id',tab)
      USING first_id,last_id;
    INSERT INTO events SELECT phase,meth,'insert',extract(epoch FROM clock_timestamp()-t)*1000,
      pg_wal_lsn_diff(pg_current_wal_insert_lsn(),lsn),pg_relation_size(tab::regclass),
      pg_relation_size(to_regclass(meth || '_idx'));
  END LOOP;
END
$$;

CREATE PROCEDURE maintenance(phase text, meth text, operation text, command text)
LANGUAGE plpgsql AS $$
DECLARE t timestamptz := clock_timestamp(); lsn pg_lsn := pg_current_wal_insert_lsn();
BEGIN
  EXECUTE command;
  INSERT INTO events SELECT phase,meth,operation,extract(epoch FROM clock_timestamp()-t)*1000,
    pg_wal_lsn_diff(pg_current_wal_insert_lsn(),lsn),pg_relation_size((meth || '_rows')::regclass),
    pg_relation_size((meth || '_idx')::regclass);
END
$$;

CREATE PROCEDURE measure(phase text, meth text, effort int)
LANGUAGE plpgsql AS $$
DECLARE q record; t timestamptz; ids int[]; p json; probe halfvec; statement text;
BEGIN
  PERFORM set_config('enable_seqscan',CASE WHEN meth='exact' THEN 'on' ELSE 'off' END,true);
  PERFORM set_config('enable_indexscan',CASE WHEN meth='exact' THEN 'off' ELSE 'on' END,true);
  PERFORM set_config('enable_indexonlyscan','off',true);
  PERFORM set_config('enable_bitmapscan','off',true);
  CASE meth
    WHEN 'ivfflat' THEN PERFORM set_config('ivfflat.probes',effort::text,true);
    WHEN 'hnsw' THEN PERFORM set_config('hnsw.ef_search',effort::text,true);
    WHEN 'lmi' THEN PERFORM set_config('lmi.probes',effort::text,true);
    WHEN 'dli' THEN PERFORM set_config('dli.probes',effort::text,true);
    ELSE NULL;
  END CASE;
  statement := format('SELECT ARRAY(SELECT id FROM %I ORDER BY embedding <=> $1 LIMIT 30)',meth || '_rows');
  SELECT embedding INTO STRICT probe FROM queries WHERE id=5;
  -- Use the timed statement itself for plan validation.
  IF meth='dli' AND effort=548 THEN
    RAISE NOTICE 'DLI_PREFLIGHT_TRACE %',phase;
    PERFORM set_config('dli.trace','on',true);
  END IF;
  EXECUTE 'EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ' || statement INTO p USING probe;
  PERFORM set_config('dli.trace','off',true);
  INSERT INTO plans VALUES (phase,meth,effort,p);
  FOR q IN SELECT * FROM queries ORDER BY id LOOP
    t := clock_timestamp();
    EXECUTE statement INTO ids USING q.embedding;
    IF q.id>4 THEN
      INSERT INTO observations VALUES (phase,meth,effort,q.id,
        extract(epoch FROM clock_timestamp()-t)*1000,ids);
    END IF;
  END LOOP;
END
$$;

CREATE PROCEDURE measure_checkpoint(phase text, n int)
LANGUAGE plpgsql AS $$
DECLARE meth text; differences int;
BEGIN
  -- Check equal IDs and identical stored halfvec values before timing.
  FOREACH meth IN ARRAY ARRAY['exact','ivfflat','hnsw','lmi','dli'] LOOP
    EXECUTE format('SELECT count(*) FROM (SELECT * FROM %I EXCEPT SELECT * FROM incoming WHERE id <= $1) d',
                   meth || '_rows') INTO differences USING n;
    IF differences<>0 THEN
      RAISE EXCEPTION 'rows differ from source at phase %, method %',phase,meth;
    END IF;
    EXECUTE format('SELECT count(*) FROM %I',meth || '_rows') INTO differences;
    IF differences<>n THEN
      RAISE EXCEPTION 'row count differs from source at phase %, method %',phase,meth;
    END IF;
  END LOOP;
  CALL measure(phase,'exact',0);
  CALL measure(phase,'ivfflat',4);
  CALL measure(phase,'ivfflat',16);
  CALL measure(phase,'hnsw',40);
  CALL measure(phase,'hnsw',100);
  CALL measure(phase,'lmi',8);
  CALL measure(phase,'lmi',32);
  CALL measure(phase,'dli',8);
  CALL measure(phase,'dli',32);
  CALL measure(phase,'dli',548);
END
$$;

CALL apply_batch('bootstrap',1,5000);
CALL maintenance('bootstrap','ivfflat','build',
  'CREATE INDEX ivfflat_idx ON ivfflat_rows USING ivfflat(embedding halfvec_cosine_ops) WITH(lists=50)');
CALL maintenance('bootstrap','hnsw','build',
  'CREATE INDEX hnsw_idx ON hnsw_rows USING hnsw(embedding halfvec_cosine_ops) WITH(m=16,ef_construction=128)');
CALL maintenance('bootstrap','lmi','build',format(
  'CREATE INDEX lmi_idx ON lmi_rows USING lmi(embedding lmi_research.lmi_halfvec_cosine_ops) WITH(lists=548,model_name=%L,model_sha256=%L)',
  'sisap300k', :'pin'));
CALL maintenance('bootstrap','dli','build',format(
  'CREATE INDEX dli_idx ON dli_rows USING dli(embedding dli_research.dli_halfvec_cosine_ops) WITH(lists=548,model_name=%L,model_sha256=%L)',
  'sisap300k', :'pin'));
ANALYZE;
CALL measure_checkpoint('bootstrap',5000);

CALL apply_batch('buffered',5001,10000);
ANALYZE;
CALL measure_checkpoint('buffered',10000);

CALL maintenance('drained','dli','whole_index_rebuild','REINDEX INDEX dli_idx');
CALL measure_checkpoint('drained',10000);

\o observations.jsonl
\pset format unaligned
\pset tuples_only on
SELECT row_to_json(o) FROM observations o ORDER BY phase,method,effort,qid;
\o plans.jsonl
SELECT to_jsonb(p) FROM plans p ORDER BY phase,method,effort;
\o events.jsonl
SELECT row_to_json(e) FROM events e;
\o
