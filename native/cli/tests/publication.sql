CREATE TABLE cli_test_model (next bytea NOT NULL);
INSERT INTO cli_test_model VALUES (decode(:'next_model', 'hex'));
CREATE FUNCTION cli_publish(token text) RETURNS text LANGUAGE sql AS $$
    SELECT cli_research.maintenance_publish('cli_items_idx', token,
             (SELECT next FROM cli_test_model), ARRAY[0,1,2]::bigint[], ARRAY[0]::bigint[], false)
$$;
CREATE FUNCTION cli_publish_assert(token text, expected text) RETURNS void LANGUAGE plpgsql AS $$
DECLARE actual text;
BEGIN
    actual := cli_publish(token);
    IF actual IS DISTINCT FROM expected THEN
        RAISE EXCEPTION 'expected CLI publication outcome %, got %', expected, actual;
    END IF;
END
$$;
CREATE FUNCTION cli_generation_assert(expected bigint) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    IF (SELECT generation FROM cli_research.generations WHERE owner='cli_items_idx'::regclass)
        IS DISTINCT FROM expected THEN
        RAISE EXCEPTION 'expected selected CLI generation %', expected;
    END IF;
END
$$;

-- An old token must fail even if the new live count happens to be unchanged.
SELECT cli_research.maintenance_prepare('cli_items_idx') AS before_update \gset
UPDATE cli_items SET payload=payload+1 WHERE id=4;
SELECT cli_publish_assert(:'before_update', 'stale');
SELECT cli_generation_assert(1);

-- An aborted insert leaves a non-tombstoned physical posting. The same
-- live preparation token remains usable once VACUUM removes that posting.
BEGIN;
INSERT INTO cli_items VALUES (9, '[1,0.125]', 0);
ROLLBACK;
SELECT cli_research.maintenance_prepare('cli_items_idx') AS token \gset
SELECT cli_publish_assert(:'token', 'deferred_invisible');
SELECT cli_generation_assert(1);
VACUUM (INDEX_CLEANUP ON, TRUNCATE OFF) cli_items;
SELECT cli_publish_assert(:'token', 'published');
SELECT cli_generation_assert(2);
SET cli.trace_search = on;
SET cli.search_budget = 1;
-- Only the affected bucket 0 moved. The new model would send some members
-- of bucket 1 to bucket 2 if they had been reassigned as well.
SELECT cli_assert(ARRAY[8]);
SELECT cli_assert(ARRAY[3,4,5,2,6], '[0,1]');
SET cli.search_budget = 100;
SELECT cli_assert(ARRAY[8,6,2,5,4,3]);
SELECT cli_research.maintenance_prepare('cli_items_idx') IS NOT NULL;
