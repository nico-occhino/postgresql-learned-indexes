\set ON_ERROR_STOP on
CREATE EXTENSION vector;
CREATE EXTENSION lmi;

CREATE TABLE lmi_fixture (id int PRIMARY KEY, embedding vector(3), note text);
INSERT INTO lmi_fixture VALUES
  (1, '[1,0,0]', NULL), (2, '[2,1,0]', NULL), (3, '[1,1,0]', NULL),
  (4, '[0,1,0]', NULL), (5, '[-1,0,0]', NULL), (6, NULL, NULL),
  (7, '[0,0,0]', NULL);

-- Capture independent exact results before building the experimental index.
-- Exclude values whose cosine distance is undefined or NULL on this path.
CREATE TABLE lmi_expected AS
SELECT array_agg(id ORDER BY distance) AS ids
FROM (SELECT id, embedding <=> '[1,0,0]' AS distance FROM lmi_fixture
      WHERE id <= 5 ORDER BY distance LIMIT 5) q;

DO $$
BEGIN
  BEGIN
    CREATE INDEX rejected_missing ON lmi_fixture USING lmi (embedding lmi_research.lmi_cosine_ops);
    RAISE EXCEPTION 'implicit list count unexpectedly accepted';
  EXCEPTION WHEN invalid_parameter_value THEN NULL;
  END;
  BEGIN
    CREATE INDEX rejected_two ON lmi_fixture USING lmi (embedding lmi_research.lmi_cosine_ops) WITH (lists=2);
    RAISE EXCEPTION 'multiple lists unexpectedly accepted';
  EXCEPTION WHEN invalid_parameter_value THEN NULL;
  END;
END
$$;

CREATE INDEX lmi_fixture_idx ON lmi_fixture USING lmi (embedding lmi_research.lmi_cosine_ops) WITH (lists=1);
ANALYZE lmi_fixture;
SET enable_seqscan = off;
EXPLAIN (COSTS OFF) SELECT id FROM lmi_fixture ORDER BY embedding <=> '[1,0,0]' LIMIT 5;

CREATE FUNCTION lmi_check(expected int[]) RETURNS void LANGUAGE plpgsql AS $$
DECLARE
  plan json;
  found_ids int[];
BEGIN
  EXECUTE 'EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
    SELECT id FROM lmi_fixture ORDER BY embedding <=> ''[1,0,0]'' LIMIT 5' INTO plan;
  IF plan->0->'Plan'->'Plans'->0->>'Index Name' IS DISTINCT FROM 'lmi_fixture_idx' THEN
    RAISE EXCEPTION 'expected an LMI index scan: %', plan;
  END IF;
  SELECT array_agg(id ORDER BY ord) INTO found_ids
  FROM (SELECT id, row_number() OVER () AS ord FROM
        (SELECT id FROM lmi_fixture ORDER BY embedding <=> '[1,0,0]' LIMIT 5) q) ordered;
  IF found_ids IS DISTINCT FROM expected THEN
    RAISE EXCEPTION 'expected %, got %', expected, found_ids;
  END IF;
END
$$;
SELECT lmi_check(ids) FROM lmi_expected;

BEGIN;
INSERT INTO lmi_fixture VALUES (8, '[8,1,0]', NULL);
SELECT lmi_check(ARRAY[1,8,2,3,4]);
ROLLBACK;
SELECT lmi_check(ids) FROM lmi_expected;

INSERT INTO lmi_fixture VALUES (8, '[8,1,0]', NULL);
UPDATE lmi_fixture SET note = 'updated' WHERE id = 1;
DELETE FROM lmi_fixture WHERE id = 2;
VACUUM lmi_fixture;
SELECT lmi_check(ARRAY[1,8,3,4,5]);
REINDEX INDEX lmi_fixture_idx;
SELECT lmi_check(ARRAY[1,8,3,4,5]);

CREATE TABLE lmi_empty (embedding vector(3));
CREATE INDEX lmi_empty_idx ON lmi_empty USING lmi (embedding lmi_research.lmi_cosine_ops) WITH (lists=1);
INSERT INTO lmi_empty VALUES ('[0,0,1]');
DO $$
BEGIN
  IF (SELECT count(*) FROM (SELECT embedding FROM lmi_empty
       ORDER BY embedding <=> '[0,0,1]' LIMIT 10) q) <> 1 THEN
    RAISE EXCEPTION 'empty build did not accept an insert';
  END IF;
END
$$;
