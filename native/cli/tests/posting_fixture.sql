CREATE FUNCTION cli_posting_fixture(regclass, text, bigint, bigint, int, int)
RETURNS text AS '$libdir/vector' LANGUAGE C STRICT;

-- Empty btree indexes reserve block zero. Only the test shim accesses their
-- later blocks. Production CLI pages will start after the CLI metapage.
CREATE TABLE cli_posting_host (id int) WITH (autovacuum_enabled = off);
CREATE INDEX cli_posting_mock ON cli_posting_host (id);
CREATE INDEX cli_posting_other ON cli_posting_host (id);
SELECT cli_posting_fixture('cli_posting_mock', 'create', 17, 0, 0, 0)::bigint AS first
\gset
SELECT cli_posting_fixture('cli_posting_mock', 'create', 21, 0, 0, 0)::bigint AS other
\gset
SELECT cli_posting_fixture('cli_posting_other', 'create', 21, 0, 0, 0);
CREATE TABLE cli_posting_anchors AS SELECT :first AS first, :other AS other;

CREATE FUNCTION cli_posting_assert(rel regclass, bucket bigint, anchor bigint, expected text)
RETURNS void LANGUAGE plpgsql AS $$
DECLARE actual text;
BEGIN
  actual := cli_posting_fixture(rel, 'check', bucket, anchor, 0, 0);
  IF actual <> expected THEN
    RAISE EXCEPTION 'CLI slots:tombstones:TID sum expected %, got %', expected, actual;
  END IF;
END
$$;

SELECT cli_posting_assert('cli_posting_mock', 17, :first, '0:0:0');
SELECT cli_posting_fixture('cli_posting_mock', 'append', 17, :first, 1, 3000);
SELECT cli_posting_assert('cli_posting_mock', 17, :first, '3000:0:4501500');
SELECT cli_posting_fixture('cli_posting_mock', 'append', 21, :other, 9, 9);
SELECT cli_posting_assert('cli_posting_mock', 21, :other, '1:0:9');

DO $$
DECLARE
  a record := (SELECT row(first, other) FROM cli_posting_anchors);
BEGIN
  BEGIN
    PERFORM cli_posting_fixture('cli_posting_mock', 'check', 17, a.f2, 0, 0);
    RAISE EXCEPTION 'CLI accepted a foreign bucket anchor';
  EXCEPTION WHEN index_corrupted THEN
    NULL;
  END;
  BEGIN
    PERFORM cli_posting_fixture('cli_posting_other', 'check', 17, a.f1, 0, 0);
    RAISE EXCEPTION 'CLI accepted an anchor from another relation';
  EXCEPTION WHEN index_corrupted THEN
    NULL;
  END;
END
$$;

CREATE TABLE cli_posting_commits (label text);
CHECKPOINT;
-- 3,000 to 6,000 crosses multiple page boundaries after the checkpoint.
BEGIN;
SET LOCAL synchronous_commit = on;
SELECT cli_posting_fixture('cli_posting_mock', 'append', 17, :first, 3001, 6000);
SELECT cli_posting_fixture('cli_posting_mock', 'prune', 17, :first, 0, 0);
-- A normal index append accompanies heap DML. The test also needs a
-- WAL-logged heap write so COMMIT durably flushes the preceding index WAL.
INSERT INTO cli_posting_commits VALUES ('after-checkpoint');
COMMIT;
SELECT cli_posting_assert('cli_posting_mock', 17, :first, '6000:3000:9000000');
