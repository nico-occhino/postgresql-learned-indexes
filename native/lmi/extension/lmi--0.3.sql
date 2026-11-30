-- This scaffold calls the PostgreSQL 18 variant of pgvector's C handler.
-- Reject a different SQL extension version before registering the AM.
DO $$
BEGIN
    IF (SELECT extversion FROM pg_catalog.pg_extension WHERE extname = 'vector')
        IS DISTINCT FROM '0.8.7' THEN
        RAISE EXCEPTION 'lmi 0.3 requires pgvector 0.8.7';
    END IF;
END
$$;

CREATE FUNCTION lmi_research.lmi_handler(internal)
RETURNS index_am_handler
AS '$libdir/vector', 'ivf_lmi_handler'
LANGUAGE C STRICT;

CREATE ACCESS METHOD lmi TYPE INDEX HANDLER lmi_research.lmi_handler;

-- The registry is a build-time import source. Existing indexes read only
-- their own copied model. Retain named rows when REINDEX is needed.
CREATE TABLE lmi_research.models (
    name text PRIMARY KEY,
    payload bytea NOT NULL
);

-- Use the same support functions and ordering operator as pgvector IVF.
CREATE OPERATOR CLASS lmi_research.lmi_cosine_ops
FOR TYPE @extschema:vector@.vector USING lmi AS
    OPERATOR 1 @extschema:vector@.<=> (@extschema:vector@.vector, @extschema:vector@.vector)
        FOR ORDER BY pg_catalog.float_ops,
    FUNCTION 1 @extschema:vector@.vector_negative_inner_product(@extschema:vector@.vector, @extschema:vector@.vector),
    FUNCTION 2 @extschema:vector@.vector_norm(@extschema:vector@.vector),
    FUNCTION 3 @extschema:vector@.vector_spherical_distance(@extschema:vector@.vector, @extschema:vector@.vector),
    FUNCTION 4 @extschema:vector@.vector_norm(@extschema:vector@.vector);

CREATE OPERATOR CLASS lmi_research.lmi_halfvec_cosine_ops
FOR TYPE @extschema:vector@.halfvec USING lmi AS
    OPERATOR 1 @extschema:vector@.<=> (@extschema:vector@.halfvec, @extschema:vector@.halfvec)
        FOR ORDER BY pg_catalog.float_ops,
    FUNCTION 1 @extschema:vector@.halfvec_negative_inner_product(@extschema:vector@.halfvec, @extschema:vector@.halfvec),
    FUNCTION 2 @extschema:vector@.l2_norm(@extschema:vector@.halfvec),
    FUNCTION 3 @extschema:vector@.halfvec_spherical_distance(@extschema:vector@.halfvec, @extschema:vector@.halfvec),
    FUNCTION 4 @extschema:vector@.l2_norm(@extschema:vector@.halfvec),
    FUNCTION 5 @extschema:vector@.ivfflat_halfvec_support(internal);

-- Exact input coordinates, without SQL-layer preprocessing. Intended for
-- golden arithmetic tests and offline numerical comparisons.
CREATE FUNCTION lmi_research.router_logits(bytea, @extschema:vector@.vector)
RETURNS real[]
AS '$libdir/vector', 'ivf_lmi_logits'
LANGUAGE C STRICT IMMUTABLE PARALLEL SAFE;
