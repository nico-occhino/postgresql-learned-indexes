-- Selector updates use ordinary PostgreSQL transactional WAL. REINDEX
-- changes the file identity, so a stale row cannot select its old roots.
CREATE TABLE dli_research.temporal_generations(
    index_oid oid NOT NULL,
    physical_file oid NOT NULL,
    generation bigint NOT NULL CHECK (generation > 1),
    root bigint NOT NULL CHECK (root > 0),
    PRIMARY KEY (index_oid, physical_file)
);
REVOKE ALL ON dli_research.temporal_generations FROM PUBLIC;

CREATE FUNCTION dli_research.compact_temporal(regclass, bytea DEFAULT NULL, boolean DEFAULT false)
RETURNS jsonb
AS '$libdir/vector', 'dli_compact_temporal'
LANGUAGE C SECURITY DEFINER SET search_path = pg_catalog, pg_temp;

-- The caller trains outside PostgreSQL while this transaction retains the
-- maintenance locks. Three network-order uint32 values describe the matrix.
CREATE FUNCTION dli_research.temporal_training(regclass, boolean DEFAULT false)
RETURNS bytea
AS '$libdir/vector', 'dli_temporal_training'
LANGUAGE C SECURITY DEFINER SET search_path = pg_catalog, pg_temp;
