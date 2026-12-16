-- L2 and inner product rank stored rows. They have no norm function, so
-- pgvector and the router use unnormalized values.
CREATE OPERATOR CLASS dli_research.dli_halfvec_l2_ops
FOR TYPE @extschema:vector@.halfvec USING dli AS
    OPERATOR 1 @extschema:vector@.<-> (@extschema:vector@.halfvec, @extschema:vector@.halfvec) FOR ORDER BY pg_catalog.float_ops,
    FUNCTION 1 @extschema:vector@.halfvec_l2_squared_distance(@extschema:vector@.halfvec, @extschema:vector@.halfvec),
    FUNCTION 3 @extschema:vector@.l2_distance(@extschema:vector@.halfvec, @extschema:vector@.halfvec),
    FUNCTION 5 @extschema:vector@.ivfflat_halfvec_support(internal);

CREATE OPERATOR CLASS dli_research.dli_halfvec_ip_ops
FOR TYPE @extschema:vector@.halfvec USING dli AS
    OPERATOR 1 @extschema:vector@.<#> (@extschema:vector@.halfvec, @extschema:vector@.halfvec) FOR ORDER BY pg_catalog.float_ops,
    FUNCTION 1 @extschema:vector@.halfvec_negative_inner_product(@extschema:vector@.halfvec, @extschema:vector@.halfvec),
    FUNCTION 3 @extschema:vector@.halfvec_spherical_distance(@extschema:vector@.halfvec, @extschema:vector@.halfvec),
    FUNCTION 4 @extschema:vector@.l2_norm(@extschema:vector@.halfvec),
    FUNCTION 5 @extschema:vector@.ivfflat_halfvec_support(internal);
