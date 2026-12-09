-- A metadata grant identifies which validated on-disk layout may be overwritten.
ALTER TABLE dli_research.temporal_posting_pool
    ADD COLUMN metadata_kind bigint NOT NULL DEFAULT 0,
    ADD CHECK (metadata_kind BETWEEN 0 AND 3),
    ADD CHECK (metadata_kind = 0 OR NOT buffer_anchor);
