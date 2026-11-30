CREATE FUNCTION dli_research.temporal_bucket_census(regclass)
RETURNS jsonb
AS '$libdir/vector', 'dli_temporal_bucket_census'
LANGUAGE C STRICT SECURITY DEFINER SET search_path = pg_catalog, pg_temp;
