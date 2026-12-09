CREATE TABLE compact_heap(id int PRIMARY KEY, v halfvec(3) NOT NULL);
CREATE INDEX compact_index ON compact_heap USING dli(v dli_research.dli_halfvec_cosine_ops)
WITH (temporal=true);
CREATE TABLE compact_events(event jsonb NOT NULL);

-- Deterministic shape-correct routers isolate lifecycle and routing here.
-- Real model training is a separate caller of the explicit maintenance API.
CREATE FUNCTION compact_test_model(b int) RETURNS bytea LANGUAGE SQL AS $$
    SELECT decode('4c4d49310300000001000000'|| CASE b WHEN 10 THEN '0a000000' ELSE '64000000' END
                  || repeat('00',4*(4+2*b)), 'hex');
$$;
CREATE FUNCTION compact_check(wanted bigint) RETURNS void LANGUAGE plpgsql AS $$
DECLARE
  q halfvec := '[1,0.123,0.21]';
  query constant text := 'SELECT id,v <=> $1 AS s FROM compact_heap ORDER BY v <=> $1';
  plan jsonb;
  original_scores float8[];
  index_scores float8[];
  unique_ids bigint;
  scored bigint;
BEGIN
  PERFORM set_config('enable_seqscan','on',true);
  PERFORM set_config('enable_indexscan','off',true);
  PERFORM set_config('enable_bitmapscan','off',true);
  PERFORM set_config('enable_indexonlyscan','off',true);
  EXECUTE 'SELECT array_agg(s) FROM ('||query||' LIMIT 30) s' INTO original_scores USING q;
  PERFORM set_config('enable_seqscan','off',true);
  PERFORM set_config('enable_indexscan','on',true);
  PERFORM set_config('dli.temporal_budget','2147483647',true);
  EXECUTE 'EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) '||query||' LIMIT 30' INTO plan USING q;
  IF NOT jsonb_path_exists(plan,'$.**."Index Name" ? (@ == "compact_index")') THEN
      RAISE EXCEPTION 'expected named multilevel index scan: %', plan;
  END IF;
  EXECUTE 'SELECT array_agg(s) FROM ('||query||' LIMIT 30) s' INTO index_scores USING q;
  EXECUTE 'SELECT count(*),count(DISTINCT id) FROM ('||query||' LIMIT '||(wanted+1)||') s'
    INTO scored,unique_ids USING q;
  IF index_scores IS DISTINCT FROM original_scores OR scored <> wanted OR unique_ids <> wanted THEN
      RAISE EXCEPTION 'multilevel scores or live population disagree with heap';
  END IF;
END $$;

DO $$
BEGIN
    IF (SELECT dli_research.temporal_status('compact_index')->>'ready') <> 'false' THEN
        RAISE EXCEPTION 'empty buffer was reported as ready';
    END IF;
END $$;
INSERT INTO compact_events SELECT dli_research.compact_temporal('compact_index');
INSERT INTO compact_heap SELECT i, ARRAY[1.0,i/100000.0,(i%31)/100.0]::float8[]::halfvec
FROM generate_series(1,5000)i;
BEGIN;
DO $$
DECLARE
    all_rows bytea := dli_research.temporal_training('compact_index');
    header bytea := dli_research.temporal_training_range('compact_index',false,0,0);
    first_part bytea := dli_research.temporal_training_range('compact_index',false,0,1729);
    last_part bytea := dli_research.temporal_training_range('compact_index',false,1729,3271);
BEGIN
    IF (dli_research.temporal_status('compact_index')->>'ready') <> 'true' OR
       octet_length(header) <> 12 OR
       (header || substring(first_part FROM 13) || substring(last_part FROM 13)) IS DISTINCT FROM all_rows THEN
        RAISE EXCEPTION 'bounded export changed source order or halfvec bytes';
    END IF;
END $$;
SELECT dli_research.compact_temporal('compact_index',compact_test_model(10));
SELECT compact_check(5000);
ROLLBACK;
DO $$
BEGIN
    IF EXISTS(SELECT FROM dli_research.temporal_generations WHERE index_oid='compact_index'::regclass) THEN
        RAISE EXCEPTION 'rollback published a hierarchy';
    END IF;
END $$;
CREATE FUNCTION compact_census_check(wanted_generation bigint, have_fallback boolean) RETURNS jsonb
LANGUAGE plpgsql AS $$
DECLARE
    census jsonb := dli_research.temporal_page_census('compact_index');
    pages bigint := (census->>'main_pages')::bigint;
    subtotal bigint;
BEGIN
    SELECT sum(value::bigint) INTO subtotal FROM jsonb_each_text(census)
    WHERE key LIKE '%_pages' AND key <> 'main_pages';
    IF pages <> subtotal
       OR pages * (census->>'block_bytes')::bigint <> pg_relation_size('compact_index')
       OR (census->>'generation')::bigint <> wanted_generation
       OR ((census->>'fallback_pages')::bigint > 0) <> have_fallback
       OR (census->>'unclassified_unreachable_pages')::bigint <= 0
       OR (census->>'reusable_pages')::bigint <> 0 THEN
        RAISE EXCEPTION 'invalid temporal page census: %', census;
    END IF;
    RETURN census;
END $$;
SELECT compact_census_check(1, false);
CREATE FUNCTION compact_planner_cost(budget int, restricted boolean DEFAULT false) RETURNS float8 LANGUAGE plpgsql AS $$
DECLARE plan jsonb;
BEGIN
    PERFORM set_config('dli.temporal_budget',budget::text,true);
    PERFORM set_config('enable_seqscan','off',true);
    EXECUTE 'EXPLAIN (FORMAT JSON) SELECT id FROM compact_heap ' ||
            CASE WHEN restricted THEN 'WHERE id % 2 = 0 ' ELSE '' END ||
            'ORDER BY v <=> ''[1,0.123,0.21]''::halfvec LIMIT 30' INTO plan;
    IF NOT jsonb_path_exists(plan,'$.**."Index Name" ? (@ == "compact_index")') THEN
        RAISE EXCEPTION 'planner diagnostic lost its named path: %', plan;
    END IF;
    RETURN (plan->0->'Plan'->>'Startup Cost')::float8;
END $$;

DO $$
BEGIN
    IF compact_planner_cost(1) IS DISTINCT FROM compact_planner_cost(2147483647) THEN
        RAISE EXCEPTION 'unpublished all-buffer index must cost the whole buffer';
    END IF;
END $$;

INSERT INTO compact_events SELECT dli_research.compact_temporal('compact_index',compact_test_model(10));
SELECT compact_check(5000);
DO $$
BEGIN
    FOR batch IN 1..10 LOOP
        INSERT INTO compact_heap SELECT i, ARRAY[1.0,i/100000.0,(i%31)/100.0]::float8[]::halfvec
        FROM generate_series(batch*5000+1,(batch+1)*5000)i;
        IF batch=10 THEN
            INSERT INTO compact_events SELECT dli_research.compact_temporal('compact_index',compact_test_model(100));
        ELSE
            INSERT INTO compact_events SELECT dli_research.compact_temporal('compact_index');
        END IF;
    END LOOP;
    IF (SELECT count(*) FROM compact_events WHERE event->>'model_reused'='true'
           AND (event->>'assigned')::int=5000 AND (event->>'target_level')::int=1) <> 9 OR
       (SELECT count(DISTINCT event->>'model_root') FROM compact_events
           WHERE (event->>'target_level')::int=1) <> 1 THEN
        RAISE EXCEPTION 'occupied merges did not retain the router and assignments';
    END IF;
END $$;

CHECKPOINT;
CREATE TABLE compact_retained AS
WITH deeper AS (
    SELECT dli_fixture_hierarchy_roots('compact_index',root,generation,3) AS roots
    FROM dli_research.temporal_generations WHERE index_oid='compact_index'::regclass
)
SELECT roots, sha256(pg_read_binary_file(pg_relation_filepath('compact_index'),
    roots[4]*8192, (roots[3]-roots[4]+1)*8192)) AS pages
FROM deeper;
INSERT INTO compact_heap SELECT i, ARRAY[1.0,i/100000.0,(i%31)/100.0]::float8[]::halfvec
FROM generate_series(55001,60000)i;
INSERT INTO compact_events SELECT dli_research.compact_temporal('compact_index',compact_test_model(10));
CHECKPOINT;

DO $$
DECLARE roots bigint[];
BEGIN
    SELECT dli_fixture_hierarchy_roots('compact_index',c.root,c.generation,3)
    INTO STRICT roots FROM dli_research.temporal_generations c WHERE index_oid='compact_index'::regclass;
    IF cardinality(roots) <> 8 OR roots[5:8] IS DISTINCT FROM (SELECT r.roots FROM compact_retained r)
       OR sha256(pg_read_binary_file(pg_relation_filepath('compact_index'),
           roots[8]*8192, (roots[7]-roots[8]+1)*8192)) IS DISTINCT FROM (SELECT pages FROM compact_retained)
    THEN
        RAISE EXCEPTION 'untouched deeper level did not preserve its roots';
    END IF;
END $$;
SELECT compact_check(60000);
DELETE FROM compact_heap WHERE id<=10;
VACUUM compact_heap;
SELECT compact_check(59990);
CREATE TABLE compact_census_before_restart AS SELECT compact_census_check(13, true) AS census;

CREATE TABLE compact_planner_before_restart AS
SELECT compact_planner_cost(2000) AS low, compact_planner_cost(2147483647) AS high;
DO $$
BEGIN
    IF NOT (SELECT low < high FROM compact_planner_before_restart) THEN
        RAISE EXCEPTION 'published hierarchy must cost less work at lower budget';
    END IF;
    IF compact_planner_cost(2000, true) IS DISTINCT FROM compact_planner_cost(2147483647, true) THEN
        RAISE EXCEPTION 'residual filters must retain conservative costing';
    END IF;
END $$;
