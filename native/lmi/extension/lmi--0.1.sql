-- This scaffold calls the PostgreSQL 18 variant of pgvector's C handler.
-- Reject a different SQL extension version before registering the AM.
DO $$
BEGIN
    IF (SELECT extversion FROM pg_catalog.pg_extension WHERE extname = 'vector')
        IS DISTINCT FROM '0.8.7' THEN
        RAISE EXCEPTION 'lmi 0.1 requires pgvector 0.8.7';
    END IF;
END
$$;

CREATE FUNCTION lmi_research.lmi_handler(internal)
RETURNS index_am_handler
AS 'MODULE_PATHNAME', 'lmi_handler'
LANGUAGE C STRICT;

CREATE ACCESS METHOD lmi TYPE INDEX HANDLER lmi_research.lmi_handler;

-- Use the same support functions and ordering operator as pgvector IVF.
-- The single list removes list selection as a source of candidate misses
-- on eligible vectors. Normalized scoring can still differ at ties.
CREATE OPERATOR CLASS lmi_research.lmi_cosine_ops
FOR TYPE @extschema:vector@.vector USING lmi AS
    OPERATOR 1 @extschema:vector@.<=> (@extschema:vector@.vector, @extschema:vector@.vector)
        FOR ORDER BY pg_catalog.float_ops,
    FUNCTION 1 @extschema:vector@.vector_negative_inner_product(@extschema:vector@.vector, @extschema:vector@.vector),
    FUNCTION 2 @extschema:vector@.vector_norm(@extschema:vector@.vector),
    FUNCTION 3 @extschema:vector@.vector_spherical_distance(@extschema:vector@.vector, @extschema:vector@.vector),
    FUNCTION 4 @extschema:vector@.vector_norm(@extschema:vector@.vector);
