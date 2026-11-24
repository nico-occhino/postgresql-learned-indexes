-- The shell checks log evidence that at least one worker really joined.
SET client_min_messages = debug1;
SET max_parallel_workers = 4;
SET max_parallel_maintenance_workers = 2;
SET min_parallel_table_scan_size = 0;

CREATE TABLE ivf_parallel_heap(id integer, embedding halfvec(3));
INSERT INTO ivf_parallel_heap
SELECT i, ARRAY[sin(i * 0.391), cos(i * 0.729), sin(i * 0.877)]::halfvec
FROM generate_series(1, 8192) AS s(i);
ALTER TABLE ivf_parallel_heap SET (parallel_workers = 2);
CREATE INDEX ivf_parallel_idx ON ivf_parallel_heap
    USING ivfflat (embedding halfvec_cosine_ops) WITH (lists = 1);
ANALYZE ivf_parallel_heap;

DO $$
DECLARE
    query halfvec := '[0.25,0.5,0.125]';
    reference integer[];
    actual integer[];
    plan jsonb;
BEGIN
    PERFORM set_config('enable_indexscan','off',true);
    PERFORM set_config('enable_bitmapscan','off',true);
    SELECT ARRAY(SELECT id FROM ivf_parallel_heap ORDER BY embedding <=> query LIMIT 30)
    INTO reference;
    PERFORM set_config('enable_indexscan','on',true);
    PERFORM set_config('enable_seqscan','off',true);
    EXECUTE 'EXPLAIN (FORMAT JSON) SELECT id FROM ivf_parallel_heap ' ||
            'ORDER BY embedding <=> $1 LIMIT 30' INTO plan USING query;
    IF NOT jsonb_path_exists(plan,'$.**."Index Name" ? (@ == "ivf_parallel_idx")') THEN
        RAISE EXCEPTION 'expected the parallel-built IVFFlat index, got %', plan;
    END IF;
    -- The index stores normalized halfvec coordinates, so compare ID
    -- membership independently of tiny within-top-30 ordering differences.
    SELECT ARRAY(SELECT id FROM (
        SELECT id FROM ivf_parallel_heap ORDER BY embedding <=> query LIMIT 30
    ) AS neighbors ORDER BY id) INTO actual;
    IF actual IS DISTINCT FROM ARRAY(SELECT id FROM unnest(reference) AS r(id) ORDER BY id)
       OR cardinality(actual) <> 30 THEN
        RAISE EXCEPTION 'parallel-built IVFFlat lost exact one-list neighbors';
    END IF;
END $$;

DROP TABLE ivf_parallel_heap;
