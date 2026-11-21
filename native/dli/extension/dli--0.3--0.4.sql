CREATE FUNCTION dli_research.temporal_status(regclass)
RETURNS jsonb
AS '$libdir/vector', 'dli_temporal_status'
LANGUAGE C STRICT;
