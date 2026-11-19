SET enable_seqscan=off;
SET lmi.probes=32;
CREATE TEMP TABLE samples(cached bool, ms float8);
DO $$
DECLARE
    q record;
    cached bool;
    got int[];
    expected int[];
    t timestamptz;
    statement constant text :=
      'SELECT array_agg(id ORDER BY ord) FROM
         (SELECT id, row_number() OVER () AS ord FROM
           (SELECT id FROM lmi_corpus ORDER BY embedding <=> $1 LIMIT 30) nearest) ranked';
    plan json;
BEGIN
    -- A parameter value is used in the same statement form as the timings.
    SELECT * INTO q FROM queries WHERE id=21;
    EXECUTE 'EXPLAIN (FORMAT JSON) ' || statement INTO plan USING q.embedding;
    IF plan::text NOT LIKE '%"Index Name": "bench_lmi"%' THEN
       RAISE EXCEPTION 'wrong cache comparison scan: %', plan;
    END IF;
    PERFORM set_config('lmi.cache_model','on',true);
    EXECUTE statement INTO got USING q.embedding;

    FOR q IN SELECT * FROM queries ORDER BY id LOOP
        expected := NULL;
        -- Reverse the pair order on alternating queries.
        FOREACH cached IN ARRAY ARRAY[q.id % 2 = 0, q.id % 2 <> 0] LOOP
            PERFORM set_config('lmi.cache_model',cached::text,true);
            t := clock_timestamp();
            EXECUTE statement INTO got USING q.embedding;
            IF q.id > 20 THEN
                INSERT INTO samples VALUES(cached,extract(epoch FROM clock_timestamp()-t)*1000);
            END IF;
            IF expected IS NULL THEN expected := got;
            ELSIF got IS DISTINCT FROM expected THEN RAISE EXCEPTION 'cache changed query %', q.id;
            END IF;
        END LOOP;
    END LOOP;
END
$$;
SELECT cached, count(*),
    percentile_cont(.5) WITHIN GROUP (ORDER BY ms) AS p50_ms,
    percentile_cont(.95) WITHIN GROUP (ORDER BY ms) AS p95_ms,
    percentile_cont(.99) WITHIN GROUP (ORDER BY ms) AS p99_ms
FROM samples GROUP BY cached ORDER BY cached;
