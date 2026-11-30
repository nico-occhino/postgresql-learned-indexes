-- Zero count returns the full matrix header only. Nonzero ranges carry
-- their row count and values. The transaction holds the source stable.
CREATE FUNCTION dli_research.temporal_training_range(regclass, boolean, bigint, bigint)
RETURNS bytea
AS '$libdir/vector', 'dli_temporal_training'
LANGUAGE C SECURITY DEFINER SET search_path = pg_catalog, pg_temp;
