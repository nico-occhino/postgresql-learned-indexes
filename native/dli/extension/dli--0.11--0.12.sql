CREATE FUNCTION dli_research.vacuum_temporal(regclass)
RETURNS jsonb
AS '$libdir/vector', 'dli_vacuum_temporal'
LANGUAGE C VOLATILE PARALLEL UNSAFE;
