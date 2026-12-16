-- Old grants identify posting pages. Only new grants can authorize an anchor.
ALTER TABLE dli_research.temporal_posting_pool
    ADD COLUMN buffer_anchor boolean NOT NULL DEFAULT false,
    ADD CHECK (NOT buffer_anchor OR end_block = first_block + 1);
