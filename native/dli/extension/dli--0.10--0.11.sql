-- Statement-level, commit-ordered wakeup. The payload is the heap OID
-- so a single trigger can serve several independently maintained indexes.
CREATE FUNCTION dli_research.notify_temporal_maintenance()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pg_temp
AS $$
BEGIN
    PERFORM pg_notify('dli_temporal_maintenance', TG_RELID::text);
    RETURN NULL;
END
$$;
