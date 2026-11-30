-- DLI v0.1 adds a separately named AM while depending on the vector and LMI
-- extension objects for operator support and immutable model import.
CREATE FUNCTION dli_research.dli_handler(internal)
RETURNS index_am_handler
AS '$libdir/vector', 'ivf_dli_handler'
LANGUAGE C STRICT;

CREATE ACCESS METHOD dli TYPE INDEX HANDLER dli_research.dli_handler;

CREATE OPERATOR CLASS dli_research.dli_cosine_ops
FOR TYPE @extschema:vector@.vector USING dli AS
    OPERATOR 1 @extschema:vector@.<=> (@extschema:vector@.vector, @extschema:vector@.vector)
        FOR ORDER BY pg_catalog.float_ops,
    FUNCTION 1 @extschema:vector@.cosine_distance(@extschema:vector@.vector, @extschema:vector@.vector),
    FUNCTION 2 @extschema:vector@.vector_norm(@extschema:vector@.vector),
    FUNCTION 3 @extschema:vector@.vector_spherical_distance(@extschema:vector@.vector, @extschema:vector@.vector),
    FUNCTION 4 @extschema:vector@.vector_norm(@extschema:vector@.vector);

CREATE OPERATOR CLASS dli_research.dli_halfvec_cosine_ops
FOR TYPE @extschema:vector@.halfvec USING dli AS
    OPERATOR 1 @extschema:vector@.<=> (@extschema:vector@.halfvec, @extschema:vector@.halfvec)
        FOR ORDER BY pg_catalog.float_ops,
    FUNCTION 1 @extschema:vector@.cosine_distance(@extschema:vector@.halfvec, @extschema:vector@.halfvec),
    FUNCTION 2 @extschema:vector@.l2_norm(@extschema:vector@.halfvec),
    FUNCTION 3 @extschema:vector@.halfvec_spherical_distance(@extschema:vector@.halfvec, @extschema:vector@.halfvec),
    FUNCTION 4 @extschema:vector@.l2_norm(@extschema:vector@.halfvec),
    FUNCTION 5 @extschema:vector@.ivfflat_halfvec_support(internal);
