-- The selector has no catalog dependency edge to its index. Clean it up
-- in the same transaction that drops the index, including cascading DDL.
CREATE FUNCTION cli_research.cleanup_dropped_selectors()
RETURNS event_trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
BEGIN
    DELETE FROM cli_research.generations AS selector
    USING pg_event_trigger_dropped_objects() AS dropped
    WHERE dropped.classid = 'pg_catalog.pg_class'::regclass
      AND dropped.objsubid = 0
      AND dropped.object_type = 'index'
      AND selector.owner = dropped.objid;
END
$$;

REVOKE ALL ON FUNCTION cli_research.cleanup_dropped_selectors() FROM PUBLIC;

CREATE EVENT TRIGGER cli_cleanup_dropped_selectors
    ON sql_drop
    EXECUTE FUNCTION cli_research.cleanup_dropped_selectors();

-- Version 0.1 could leave selectors after a committed drop.
DELETE FROM cli_research.generations AS selector
WHERE NOT EXISTS (SELECT FROM pg_catalog.pg_class WHERE oid = selector.owner);
