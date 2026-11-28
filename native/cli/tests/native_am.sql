CREATE EXTENSION vector;
CREATE EXTENSION cli;
CREATE TABLE cli_items (
    id integer NOT NULL,
    embedding halfvec(2) NOT NULL,
    payload integer NOT NULL DEFAULT 0
) WITH (fillfactor = 70, autovacuum_enabled = off);
INSERT INTO cli_items (id, embedding) VALUES
    (1, '[1,0]'), (2, '[1,0.25]'), (3, '[0,1]'),
    (4, '[0.25,1]'), (5, '[0.5,1]'), (6, '[0.75,1]');
SELECT cli_research.heap_digest('cli_items', 'embedding') AS digest \gset
BEGIN;
SET LOCAL cli.build_bucket_max = 10;
\if :centroid
SET LOCAL cli.build_entropy = 0;
SET LOCAL cli.build_imbalance = off;
\else
SET LOCAL cli.build_entropy = 0.75;
SET LOCAL cli.build_imbalance = on;
\endif
SELECT set_config('cli.build_model', :'model', true) IS NOT NULL;
SELECT set_config('cli.build_heap_digest', :'digest', true) IS NOT NULL;
CREATE INDEX cli_items_idx ON cli_items USING cli (embedding cli_research.halfvec_cosine_ops);
COMMIT;

CREATE FUNCTION cli_ids(query halfvec, named_plan bool) RETURNS integer[]
LANGUAGE plpgsql AS $$
DECLARE
    plan jsonb;
    ids integer[];
BEGIN
    PERFORM set_config('enable_seqscan', CASE WHEN named_plan THEN 'off' ELSE 'on' END, true);
    PERFORM set_config('enable_indexscan', CASE WHEN named_plan THEN 'on' ELSE 'off' END, true);
    EXECUTE 'EXPLAIN (FORMAT JSON) SELECT id FROM cli_items ORDER BY embedding <=> $1'
        INTO plan USING query;
    IF named_plan AND (plan #>> '{0,Plan,Index Name}') IS DISTINCT FROM 'cli_items_idx' THEN
        RAISE EXCEPTION 'expected a named CLI scan, found %', plan;
    END IF;
    IF NOT named_plan AND plan #>> '{0,Plan,Node Type}' IS DISTINCT FROM 'Sort' THEN
        RAISE EXCEPTION 'expected independent exact sort, found %', plan;
    END IF;
    EXECUTE 'SELECT ARRAY(SELECT id FROM cli_items ORDER BY embedding <=> $1)'
        INTO ids USING query;
    RETURN ids;
END
$$;

CREATE FUNCTION cli_assert(expected integer[], query halfvec DEFAULT '[1,0]') RETURNS void
LANGUAGE plpgsql AS $$
DECLARE
    actual integer[];
BEGIN
    actual := cli_ids(query, true);
    IF actual IS DISTINCT FROM expected THEN
        RAISE EXCEPTION 'CLI membership expected %, got %', expected, actual;
    END IF;
END
$$;

SET cli.search_budget = 100;
SET cli.trace_search = on;
SELECT cli_assert(ARRAY[1,2,6,5,4,3]);
DO $$
BEGIN
    IF cli_ids('[1,0]', true) IS DISTINCT FROM cli_ids('[1,0]', false) THEN
        RAISE EXCEPTION 'CLI exhaustive order differs from stored halfvec cosine';
    END IF;
END
$$;
SET cli.search_budget = 1;
SELECT cli_assert(ARRAY[1,2]);
\if :centroid
-- Both centroid logits are equal; only the lower stable ID is probed.
SELECT cli_assert(ARRAY[2,1], '[1,1]');
\endif
