-- Use SELECT function(...) in the target list so the client can stream.
CREATE FUNCTION dli_research.temporal_training_stream(regclass, boolean, bigint[])
RETURNS SETOF bytea
AS '$libdir/vector', 'dli_temporal_training_stream'
LANGUAGE C SECURITY DEFINER SET search_path = pg_catalog, pg_temp;
