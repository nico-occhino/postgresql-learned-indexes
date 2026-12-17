-- The JSON export is one value and fails between 6 and 9 million members.
CREATE FUNCTION cli_research.maintenance_stream(regclass) RETURNS SETOF bytea
AS '$libdir/vector', 'cli_maintenance_stream' LANGUAGE C STRICT VOLATILE PARALLEL UNSAFE;
