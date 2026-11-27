CREATE EXTENSION vector;
CREATE EXTENSION lmi;
CREATE EXTENSION dli;
CREATE TABLE consolidation_heap(id int PRIMARY KEY, embedding halfvec(3) NOT NULL);
CREATE INDEX consolidation_idx ON consolidation_heap USING dli(embedding dli_research.dli_halfvec_cosine_ops)
    WITH (temporal=true, recycle_postings=true, recycle_drained_buffer=true,
          recycle_buffer_anchors=true, recycle_metadata=true);

CREATE FUNCTION consolidation_model(b int) RETURNS bytea LANGUAGE SQL AS $$
    SELECT decode('4c4d49310300000001000000'||CASE b WHEN 10 THEN '0a000000' ELSE '64000000' END
                  ||repeat('00',4*(4+2*b)), 'hex');
$$;

DO $$
DECLARE first_id int;
DECLARE event jsonb;
BEGIN
    IF current_setting('dli.temporal_consolidate') <> 'off' THEN
        RAISE EXCEPTION 'consolidation must be opt-in';
    END IF;
    FOR batch IN 1..13 LOOP
        first_id := (batch-1)*5000+1;
        INSERT INTO consolidation_heap
            SELECT i, ARRAY[1.0, i/100000.0, (i%311)/1000.0]::float8[]::halfvec
            FROM generate_series(first_id, first_id+4999) i;
        event := dli_research.compact_temporal('consolidation_idx',
                    CASE batch WHEN 1 THEN consolidation_model(10)
                               WHEN 11 THEN consolidation_model(100)
                               WHEN 12 THEN consolidation_model(10) END);
        IF (event->>'target_level')::int <> (CASE batch WHEN 11 THEN 2 ELSE 1 END) THEN
            RAISE EXCEPTION 'unexpected E1 publication: %', event;
        END IF;
    END LOOP;
END $$;

INSERT INTO consolidation_heap
    SELECT i, ARRAY[1.0, i/100000.0, (i%311)/1000.0]::float8[]::halfvec
    FROM generate_series(65001, 70000) i;

-- The same physical state remains available after rolling back the E1
-- control publication. The opt-in path consumes the same buffer.
BEGIN;
DO $$
DECLARE event jsonb := dli_research.compact_temporal('consolidation_idx');
BEGIN
    IF (event->>'target_level')::int <> 1 OR (event->>'entries')::int <> 15000 THEN
        RAISE EXCEPTION 'E1 known answer changed: %', event;
    END IF;
END $$;
ROLLBACK;

SET dli.temporal_consolidate=on;
DO $$
DECLARE event jsonb := dli_research.compact_temporal('consolidation_idx');
BEGIN
    IF (event->>'target_level')::int <> 2 OR (event->>'entries')::int <> 70000
       OR (event->>'retained_levels')::int <> 0 OR NOT (event->>'model_reused')::boolean
       OR (event->>'retained_entries_copied')::int <> 55000 THEN
        RAISE EXCEPTION 'incorrect consolidation publication: %', event;
    END IF;
END $$;

CREATE FUNCTION consolidation_check(expected int DEFAULT 70000) RETURNS void LANGUAGE plpgsql AS $$
DECLARE q halfvec := '[1,0.123,0.21]';
DECLARE gold int[];
DECLARE got int[];
DECLARE plan jsonb;
DECLARE n int;
BEGIN
    PERFORM set_config('enable_indexscan','off',true);
    PERFORM set_config('enable_bitmapscan','off',true);
    SELECT ARRAY(SELECT id FROM consolidation_heap ORDER BY embedding <=> q, id LIMIT 30)
        INTO gold;
    PERFORM set_config('enable_seqscan','off',true);
    PERFORM set_config('enable_indexscan','on',true);
    PERFORM set_config('dli.temporal_budget','2147483647',true);
    EXECUTE 'EXPLAIN (FORMAT JSON) SELECT id FROM consolidation_heap ORDER BY embedding <=> $1 LIMIT 40'
        INTO plan USING q;
    IF NOT jsonb_path_exists(plan, '$.**."Index Name" ? (@ == "consolidation_idx")') THEN
        RAISE EXCEPTION 'consolidation search missed the native index';
    END IF;
    SELECT ARRAY(SELECT id FROM (
        SELECT id, embedding FROM consolidation_heap ORDER BY embedding <=> q LIMIT 40
        ) rows ORDER BY embedding <=> q, id LIMIT 30) INTO got;
    SELECT count(DISTINCT id) INTO n FROM (
        SELECT id FROM consolidation_heap ORDER BY embedding <=> q LIMIT expected+1
    ) rows;
    IF got IS DISTINCT FROM gold OR n <> expected THEN
        RAISE EXCEPTION 'consolidated full search differs from exact or contains duplicate IDs';
    END IF;
END $$;
SELECT consolidation_check();
