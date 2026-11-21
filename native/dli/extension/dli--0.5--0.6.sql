CREATE FUNCTION dli_research.temporal_page_census(regclass)
RETURNS jsonb
AS '$libdir/vector', 'dli_temporal_page_census'
LANGUAGE C STRICT SECURITY DEFINER SET search_path = pg_catalog, pg_temp;
