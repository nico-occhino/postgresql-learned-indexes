-- Controlled whole-index rebuild. The replacement model is a fresh
-- registry row, pinned to its bytes. Both reloptions and relfilenode must
-- roll back together if publication aborts.
INSERT INTO lmi_research.models VALUES ('dli-rebuild-alternate', decode(:'alt_model','hex'));
SELECT encode(sha256(payload),'hex') AS original_pin
FROM lmi_research.models WHERE name='fixture' \gset
SELECT encode(sha256(payload),'hex') AS alternate_pin
FROM lmi_research.models WHERE name='dli-rebuild-alternate' \gset

CREATE TABLE dli_rebuild_fixture(id int PRIMARY KEY, v halfvec(2) NOT NULL);
INSERT INTO dli_rebuild_fixture VALUES (1,'[1,0]'),(2,'[0,1]');
CREATE INDEX dli_rebuild_idx ON dli_rebuild_fixture
  USING dli (v dli_research.dli_halfvec_cosine_ops)
  WITH (lists=2, model_name='fixture', model_sha256=:'original_pin');
INSERT INTO dli_rebuild_fixture VALUES (3,'[0.1,1]');

CREATE FUNCTION dli_rebuild_check(expected int[]) RETURNS void
LANGUAGE plpgsql AS $$
DECLARE
  plan json;
  actual int[];
  ordered_query constant text :=
    'SELECT id FROM dli_rebuild_fixture ORDER BY v <=> ''[0,1]''::halfvec LIMIT 10';
BEGIN
  EXECUTE 'EXPLAIN (FORMAT JSON) ' || ordered_query INTO plan;
  IF plan #>> '{0,Plan,Plans,0,Index Name}' IS DISTINCT FROM 'dli_rebuild_idx' THEN
    RAISE EXCEPTION 'DLI rebuild fixture did not use its named index: %',plan;
  END IF;
  EXECUTE 'SELECT ARRAY(' || ordered_query || ')' INTO actual;
  IF actual IS DISTINCT FROM expected THEN
    RAISE EXCEPTION 'DLI rebuilt generation returned %, expected %',actual,expected;
  END IF;
END
$$;

SET enable_seqscan=off;
SET dli.probes=1;
SET dli.trace=on;
SELECT dli_rebuild_check(ARRAY[2,3]);
CREATE TEMP TABLE dli_previous_generation AS
SELECT pg_relation_filenode('dli_rebuild_idx') AS file, reloptions
FROM pg_class WHERE oid='dli_rebuild_idx'::regclass;

BEGIN;
ALTER INDEX dli_rebuild_idx
  SET (model_name='dli-rebuild-alternate', model_sha256=:'alternate_pin');
REINDEX INDEX dli_rebuild_idx;
-- The alternate model routes every row to bucket zero. This query sees
-- the privately rebuilt model and its matching postings in this transaction.
SELECT dli_rebuild_check(ARRAY[2,3,1]);
ROLLBACK;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM dli_previous_generation g, pg_class c
    WHERE c.oid='dli_rebuild_idx'::regclass
      AND pg_relation_filenode(c.oid)=g.file AND c.reloptions=g.reloptions
  ) THEN
    RAISE EXCEPTION 'DLI rollback did not restore both catalog and physical generation';
  END IF;
END
$$;
SELECT dli_rebuild_check(ARRAY[2,3]);

BEGIN;
ALTER INDEX dli_rebuild_idx
  SET (model_name='dli-rebuild-alternate', model_sha256=:'alternate_pin');
REINDEX INDEX dli_rebuild_idx;
COMMIT;
SELECT dli_rebuild_check(ARRAY[2,3,1]);
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM dli_previous_generation
             WHERE file=pg_relation_filenode('dli_rebuild_idx')) THEN
    RAISE EXCEPTION 'DLI committed rebuild did not replace the physical generation';
  END IF;
END
$$;

INSERT INTO dli_rebuild_fixture VALUES (4,'[1,1]');
SELECT dli_rebuild_check(ARRAY[2,3,4,1]);

-- Repeat under the original pinned model. Row 4 moves from buffer to
-- bucket zero. Its disappearance at one probe and presence at two probes
-- prove we are reading the new model together with its new posting layout.
CHECKPOINT;
BEGIN;
ALTER INDEX dli_rebuild_idx
  SET (model_name='fixture', model_sha256=:'original_pin');
REINDEX INDEX dli_rebuild_idx;
COMMIT;
SELECT dli_rebuild_check(ARRAY[2,3]);
SET dli.probes=2;
SELECT dli_rebuild_check(ARRAY[2,3,4,1]);
