-- The normal AM fixture has already built this index in a fresh 0.2 install.
CREATE TEMP TABLE cli_drop_probe AS SELECT 'cli_items_idx'::regclass::oid AS id;

CREATE FUNCTION pg_temp.cli_selector_count(expected integer) RETURNS void
LANGUAGE plpgsql AS $$
DECLARE actual integer;
BEGIN
    SELECT count(*) INTO actual FROM cli_research.generations
    JOIN cli_drop_probe ON id = owner;
    IF actual <> expected THEN
        RAISE EXCEPTION 'expected % selector rows, found %', expected, actual;
    END IF;
END
$$;

DO $$
BEGIN
    IF (SELECT extversion FROM pg_extension WHERE extname = 'cli') <> '0.2' THEN
        RAISE EXCEPTION 'fresh CLI install did not apply version 0.2';
    END IF;
END
$$;

SELECT pg_temp.cli_selector_count(1);
BEGIN;
DROP TABLE cli_items;
SELECT pg_temp.cli_selector_count(0);
ROLLBACK;
SELECT pg_temp.cli_selector_count(1);

-- An ordinary index owner can drop the index but cannot write the selector.
CREATE ROLE cli_drop_owner;
ALTER TABLE cli_items OWNER TO cli_drop_owner;
SET ROLE cli_drop_owner;
DROP INDEX cli_items_idx;
RESET ROLE;
SELECT pg_temp.cli_selector_count(0);
