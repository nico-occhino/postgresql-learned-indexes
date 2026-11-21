-- A range is [first_block, end_block). Keep retired component provenance
-- even when a later aborted reservation physically rewrites one of its pages.
CREATE TABLE dli_research.temporal_posting_pool (
    index_oid oid NOT NULL,
    physical_file oid NOT NULL,
    first_block bigint NOT NULL CHECK (first_block > 0),
    end_block bigint NOT NULL CHECK (end_block > first_block AND end_block < 4294967295),
    retired_component bigint NOT NULL CHECK (retired_component > 0),
    retired_generation bigint NOT NULL CHECK (retired_generation > 1),
    retired_xid xid8 NOT NULL,
    PRIMARY KEY (index_oid, physical_file, first_block)
);
CREATE SEQUENCE dli_research.temporal_recycle_component AS bigint
    START WITH 4611686018427387904 MINVALUE 4611686018427387904;
REVOKE ALL ON dli_research.temporal_posting_pool FROM PUBLIC;
REVOKE ALL ON SEQUENCE dli_research.temporal_recycle_component FROM PUBLIC;
