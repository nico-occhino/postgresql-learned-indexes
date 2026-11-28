CREATE TABLE cli_research.generations (
    owner oid NOT NULL,
    tablespace_id oid NOT NULL,
    database_id oid NOT NULL,
    file_number oid NOT NULL,
    generation bigint NOT NULL CHECK (generation > 0),
    root bigint NOT NULL CHECK (root > 0),
    PRIMARY KEY (owner, tablespace_id, database_id, file_number)
);
REVOKE ALL ON cli_research.generations FROM PUBLIC;
CREATE FUNCTION cli_research.handler(internal)
RETURNS index_am_handler AS '$libdir/vector', 'cli_handler' LANGUAGE C STRICT;
CREATE ACCESS METHOD cli TYPE INDEX HANDLER cli_research.handler;
CREATE OPERATOR CLASS cli_research.halfvec_cosine_ops
FOR TYPE @extschema:vector@.halfvec USING cli AS
    OPERATOR 1 @extschema:vector@.<=> (@extschema:vector@.halfvec, @extschema:vector@.halfvec)
        FOR ORDER BY pg_catalog.float_ops,
    FUNCTION 1 @extschema:vector@.cosine_distance(@extschema:vector@.halfvec, @extschema:vector@.halfvec),
    FUNCTION 2 @extschema:vector@.l2_norm(@extschema:vector@.halfvec),
    FUNCTION 3 @extschema:vector@.halfvec_spherical_distance(@extschema:vector@.halfvec, @extschema:vector@.halfvec),
    FUNCTION 4 @extschema:vector@.l2_norm(@extschema:vector@.halfvec),
    FUNCTION 5 @extschema:vector@.ivfflat_halfvec_support(internal);
CREATE FUNCTION cli_research.heap_digest(regclass, name)
RETURNS text AS '$libdir/vector', 'cli_heap_digest' LANGUAGE C STRICT VOLATILE;

CREATE FUNCTION cli_research.maintenance_prepare(regclass) RETURNS text
AS '$libdir/vector', 'cli_maintenance_prepare' LANGUAGE C STRICT VOLATILE PARALLEL UNSAFE;

-- The owner supplies trained LMI1, sorted stable output IDs, affected old
-- bucket IDs, and whether this was a recluster that resets the baseline.
CREATE FUNCTION cli_research.maintenance_publish(regclass, text, bytea, bigint[], bigint[], boolean)
RETURNS text AS '$libdir/vector', 'cli_maintenance_publish' LANGUAGE C STRICT VOLATILE PARALLEL UNSAFE;

CREATE FUNCTION cli_research.maintenance_export(regclass) RETURNS jsonb
AS '$libdir/vector', 'cli_maintenance_export' LANGUAGE C STRICT VOLATILE PARALLEL UNSAFE;
CREATE FUNCTION cli_research.maintenance_publish(regclass, text, bytea, bigint[], bigint[], boolean, boolean)
RETURNS text AS '$libdir/vector', 'cli_maintenance_publish' LANGUAGE C STRICT VOLATILE PARALLEL UNSAFE;
