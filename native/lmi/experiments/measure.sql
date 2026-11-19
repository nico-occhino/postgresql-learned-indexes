CREATE TABLE observations(method text, effort int, qid int, ms float8, ids int[], PRIMARY KEY(method,effort,qid));
CREATE TABLE plans(method text, effort int, mode text, plan json);

CREATE PROCEDURE run_point(method text, effort int, tab regclass, expected_index text)
LANGUAGE plpgsql AS $$
DECLARE
    q record;
    ids int[];
    t timestamptz;
    elapsed float8;
    plan json;
    stmt text := format('SELECT array_agg(id ORDER BY ord) FROM
       (SELECT id, row_number() OVER () AS ord FROM
        (SELECT id FROM %s ORDER BY embedding <=> $1 LIMIT 30) a) b', tab);
    point_query text := format('SELECT id FROM %s ORDER BY embedding <=> $1 LIMIT 30', tab);
    probe queries.embedding%TYPE;
BEGIN
    CASE method
    WHEN 'ivfflat' THEN PERFORM set_config('ivfflat.probes', effort::text, true);
    WHEN 'hnsw' THEN PERFORM set_config('hnsw.ef_search', effort::text, true);
    WHEN 'lmi' THEN PERFORM set_config('lmi.probes', effort::text, true);
    ELSE NULL;
    END CASE;
    SELECT embedding INTO probe FROM queries WHERE id=21;
    PERFORM set_config('enable_seqscan', 'on', true);
    EXECUTE 'EXPLAIN (FORMAT JSON) ' || point_query INTO plan USING probe;
    INSERT INTO plans VALUES (method,effort,'default',plan);
    IF expected_index IS NOT NULL THEN
        PERFORM set_config('enable_seqscan', 'off', true);
    ELSE
        PERFORM set_config('enable_indexscan', 'off', true);
        PERFORM set_config('enable_indexonlyscan', 'off', true);
        PERFORM set_config('enable_bitmapscan', 'off', true);
    END IF;
    FOR q IN SELECT * FROM queries ORDER BY id LOOP
        t := clock_timestamp();
        EXECUTE stmt INTO ids USING q.embedding;
        elapsed := extract(epoch FROM clock_timestamp()-t)*1000;
        IF q.id > 20 THEN INSERT INTO observations VALUES (method,effort,q.id,elapsed,ids); END IF;
    END LOOP;
    EXECUTE 'EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ' || point_query INTO plan USING probe;
    IF expected_index IS NOT NULL AND plan->0->'Plan'->'Plans'->0->>'Index Name' IS DISTINCT FROM expected_index THEN
        RAISE EXCEPTION 'unexpected benchmark plan %', plan;
    ELSIF expected_index IS NULL AND plan::text NOT LIKE '%"Seq Scan"%' THEN
        RAISE EXCEPTION 'exact benchmark did not use a sequential scan';
    END IF;
    INSERT INTO plans VALUES (method,effort,'measured',plan);
    IF method = 'lmi' THEN
        RAISE NOTICE 'Trace for LMI probe point %, query 21 (outside timing)', effort;
        PERFORM set_config('lmi.trace','on',true);
        EXECUTE stmt INTO ids USING probe;
    END IF;
END
$$;
