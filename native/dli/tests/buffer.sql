-- This test builds one frozen learned level plus an initially empty buffer.
-- New ordinary inserts are routed only to the extra buffer list; each scan
-- evaluates that complete list together with the requested learned buckets.
CREATE EXTENSION dli;
INSERT INTO lmi_research.models VALUES ('fixture', decode(:'model','hex'))
ON CONFLICT (name) DO NOTHING;

CREATE TABLE dli_fixture (id int PRIMARY KEY, embedding vector(2) NOT NULL);
INSERT INTO dli_fixture VALUES
    (1, '[1,0]'), (2, '[2,1]'), (3, '[1,2]'), (4, '[0,1]');
CREATE INDEX dli_fixture_idx ON dli_fixture
    USING dli (embedding dli_research.dli_cosine_ops)
    WITH (lists=2, model_name='fixture');

SET enable_seqscan=off;
SET dli.probes=1;
SET dli.trace=on;

-- The registry is a build input, not a query-time dependency. Replace its
-- payload temporarily with a valid router that sends every query to bucket 0.
-- The on-disk copy must still route [0,1] to the bucket holding id 4.
CREATE TEMP TABLE dli_original_model AS
    SELECT payload FROM lmi_research.models WHERE name='fixture';
UPDATE lmi_research.models
SET payload=decode(:'alt_model','hex') WHERE name='fixture';
DO $$
DECLARE nearest int; plan json;
BEGIN
  EXECUTE 'EXPLAIN (FORMAT JSON) SELECT id FROM dli_fixture ORDER BY embedding <=> ''[0,1]'' LIMIT 1' INTO plan;
  IF plan #>> '{0,Plan,Plans,0,Index Name}' IS DISTINCT FROM 'dli_fixture_idx' THEN
    RAISE EXCEPTION 'DLI index path was not selected for registry-independence check: %', plan;
  END IF;
  SELECT id INTO nearest FROM dli_fixture ORDER BY embedding <=> '[0,1]'::vector LIMIT 1;
  IF nearest <> 4 THEN
    RAISE EXCEPTION 'DLI scan depended on changed registry model; expected id 4, got %', nearest;
  END IF;
END
$$;
UPDATE lmi_research.models m SET payload=s.payload
FROM dli_original_model s WHERE m.name='fixture';

CREATE FUNCTION dli_check(expected int[], query_vector vector DEFAULT '[1,0]')
RETURNS void LANGUAGE plpgsql AS $$
DECLARE
    got int[];
    plan json;
BEGIN
    EXECUTE 'EXPLAIN (FORMAT JSON)
        SELECT id FROM dli_fixture ORDER BY embedding <=> $1 LIMIT 10'
        INTO plan USING query_vector;
    IF plan->0->'Plan'->'Plans'->0->>'Index Name' IS DISTINCT FROM 'dli_fixture_idx' THEN
        RAISE EXCEPTION 'DLI index path was not selected: %', plan;
    END IF;
    SELECT array_agg(id ORDER BY ord) INTO got FROM
        (SELECT id, row_number() OVER () AS ord FROM
         (SELECT id FROM dli_fixture ORDER BY embedding <=> query_vector LIMIT 10) q) x;
    IF got IS DISTINCT FROM expected THEN
        RAISE EXCEPTION 'Expected %, got %', expected, got;
    END IF;
END
$$;

-- Function SET clauses isolate planner settings from the indexed query in
-- the caller, including when both checks run in one transaction.
CREATE FUNCTION dli_exact_ids(query_vector vector) RETURNS int[]
LANGUAGE plpgsql
SET enable_seqscan = on
SET enable_indexscan = off
SET enable_indexonlyscan = off
SET enable_bitmapscan = off
SET max_parallel_workers_per_gather = 0
AS $$
DECLARE
  exact_ids int[];
  plan jsonb;
  scan_nodes text[];
  exact_query constant text :=
    'SELECT array_agg(id ORDER BY embedding <=> $1, id) FROM dli_fixture';
BEGIN
  EXECUTE 'EXPLAIN (FORMAT JSON) ' || exact_query INTO plan USING query_vector;
  -- An aggregate can add a Sort. Inspect every scan below the root.
  WITH RECURSIVE nodes(node) AS (
    SELECT plan #> '{0,Plan}'
    UNION ALL
    SELECT child.value FROM nodes
    CROSS JOIN LATERAL jsonb_array_elements(nodes.node->'Plans') AS child
  )
  SELECT array_agg((node->>'Node Type') || ':' || coalesce(node->>'Relation Name',''))
  INTO scan_nodes FROM nodes WHERE node->>'Node Type' LIKE '%Scan';
  IF scan_nodes IS DISTINCT FROM ARRAY['Seq Scan:dli_fixture'] THEN
    RAISE EXCEPTION 'DLI exact oracle did not use a heap sequential scan: %', plan;
  END IF;
  EXECUTE exact_query INTO exact_ids USING query_vector;
  RETURN exact_ids;
END
$$;

-- An index may be created before the heap has any tuples. Its learned lists
-- and reserved buffer directory entry must still form a searchable structure
-- after a later batch insert. Duplicate vectors exercise equal-score handling:
-- membership and score are asserted, but arbitrary tie order is not prescribed.
CREATE TABLE dli_empty_fixture (id int PRIMARY KEY, embedding vector(2) NOT NULL);
CREATE INDEX dli_empty_fixture_idx ON dli_empty_fixture
    USING dli (embedding dli_research.dli_cosine_ops)
    WITH (lists=2, model_name='fixture');
INSERT INTO dli_empty_fixture VALUES (10, '[1,0]'), (11, '[1,0]');
DO $$
DECLARE got int[]; plan json; max_distance float8;
BEGIN
  EXECUTE 'EXPLAIN (FORMAT JSON) SELECT id FROM dli_empty_fixture ORDER BY embedding <=> ''[1,0]'' LIMIT 2' INTO plan;
  IF plan #>> '{0,Plan,Plans,0,Index Name}' IS DISTINCT FROM 'dli_empty_fixture_idx' THEN
    RAISE EXCEPTION 'empty-built DLI index path was not selected: %', plan;
  END IF;
  SELECT array_agg(id), max(distance) INTO got, max_distance FROM
    (SELECT id, embedding <=> '[1,0]'::vector AS distance
     FROM dli_empty_fixture ORDER BY distance LIMIT 2) q;
  IF cardinality(got) <> 2 OR NOT (got @> ARRAY[10,11]) OR max_distance <> 0 THEN
    RAISE EXCEPTION 'empty-built DLI lost a batch insert or mishandled equal scores: ids %, max distance %', got, max_distance;
  END IF;
END
$$;

-- Prove the buffer is searched even with only one learned bucket probed.
-- Without the always-included buffer list, id 1 would beat every base entry.
INSERT INTO dli_fixture VALUES (5, '[1,0.99]');
DO $$
DECLARE nearest int;
BEGIN
    SELECT id INTO nearest FROM dli_fixture
    ORDER BY embedding <=> '[1,1]'::vector LIMIT 1;
    IF nearest <> 5 THEN
        RAISE EXCEPTION 'new buffer entry did not participate in nearest search: %', nearest;
    END IF;
END
$$;

-- A rolled-back insertion may have left physical work, but must not become a
-- visible result. The heap snapshot, not the buffer posting, decides that.
BEGIN;
INSERT INTO dli_fixture VALUES (6, '[0.9998,0.0002]');
ROLLBACK;
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM dli_fixture WHERE id=6) THEN
        RAISE EXCEPTION 'rolled-back DLI buffer row became visible';
    END IF;
END
$$;

-- Both learned buckets plus the buffer must reproduce the exact small fixture.
SET dli.probes=2;
SELECT dli_exact_ids('[1,0]'::vector) AS exact_ids \gset
SELECT dli_check(:'exact_ids'::int[]);

-- VACUUM must remove the rolled-back physical TID from the buffer list.
VACUUM dli_fixture;
SELECT dli_check(:'exact_ids'::int[]);

-- Vector updates create a new heap version and a new buffer posting. Deletes
-- leave the old posting to PostgreSQL's dead-TID cleanup contract. Compare
-- against a newly computed SQL oracle after both mutations.
UPDATE dli_fixture SET embedding='[0,1]' WHERE id=5;
DELETE FROM dli_fixture WHERE id=4;
-- A heap-only update can follow a HOT chain without producing a new vector
-- posting. The AM must still leave the SQL-visible result set unchanged.
ALTER TABLE dli_fixture ADD COLUMN note int NOT NULL DEFAULT 0;
UPDATE dli_fixture SET note=1 WHERE id=1;
SELECT dli_exact_ids('[1,0]'::vector) AS mutated_ids \gset
SELECT dli_check(:'mutated_ids'::int[]);
VACUUM dli_fixture;
SELECT dli_check(:'mutated_ids'::int[]);

-- A replacement build must include the current base and all visible buffer
-- rows, then remain queryable through the same AM after relfilenode swap.
REINDEX INDEX dli_fixture_idx;
SELECT dli_check(:'mutated_ids'::int[]);
