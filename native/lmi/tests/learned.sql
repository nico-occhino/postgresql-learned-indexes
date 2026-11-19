CREATE EXTENSION vector;
CREATE EXTENSION lmi VERSION '0.2';
INSERT INTO lmi_research.models VALUES ('fixture',decode(:'model','hex'));
CREATE TABLE learned (id int PRIMARY KEY, embedding vector(2) NOT NULL);
INSERT INTO learned VALUES (1,'[1,0]'), (2,'[2,1]'), (3,'[1,2]'), (4,'[0,1]');
SELECT array_agg(id ORDER BY distance) AS reference FROM
  (SELECT id, embedding <=> '[1,0]' AS distance FROM learned ORDER BY distance) q \gset
CREATE INDEX learned_idx ON learned USING lmi (embedding lmi_research.lmi_cosine_ops)
  WITH (lists=2, model_name='fixture');
SET enable_seqscan=off;
SET lmi.trace=on;

CREATE FUNCTION learned_check(expected int[], query_vector vector DEFAULT '[1,0]') RETURNS void
LANGUAGE plpgsql AS $$
DECLARE
    got int[];
    plan json;
BEGIN
    EXECUTE 'EXPLAIN (FORMAT JSON)
        SELECT id FROM learned ORDER BY embedding <=> $1 LIMIT 10'
        INTO plan USING query_vector;
    IF plan->0->'Plan'->'Plans'->0->>'Index Name' IS DISTINCT FROM 'learned_idx' THEN
        RAISE EXCEPTION 'wrong execution path: %',plan;
    END IF;
    SELECT array_agg(id ORDER BY ord) INTO got FROM
        (SELECT id, row_number() OVER () AS ord FROM
         (SELECT id FROM learned ORDER BY embedding <=> query_vector LIMIT 10) q) x;
    IF got IS DISTINCT FROM expected THEN RAISE EXCEPTION 'Expected %, got %',expected,got; END IF;
END
$$;

-- Golden routing: ReLU(x,y) with identity output ranks x-axis before
-- y-axis on equal logits. Each bucket initially has two entries.
SET lmi.probes=1;
SELECT learned_check(ARRAY[1,2]);
SELECT learned_check(ARRAY[4,3], '[0,1]');
SELECT learned_check(ARRAY[2,1], '[1,1]');
SET lmi.probes=2;
SELECT learned_check(:'reference'::int[]);
SET lmi.probes=1;
BEGIN;
INSERT INTO learned VALUES (5,'[5,1]');
SELECT learned_check(ARRAY[1,5,2]);
ROLLBACK;
SELECT learned_check(ARRAY[1,2]);

INSERT INTO learned VALUES (5,'[5,1]');
UPDATE learned SET embedding='[1,3]' WHERE id=3;
DELETE FROM learned WHERE id=4;
VACUUM learned;
SET lmi.probes=2;
SELECT learned_check(ARRAY[1,5,2,3]);
REINDEX INDEX learned_idx;
SELECT learned_check(ARRAY[1,5,2,3]);

-- Existing indexes own the model. Removing the import source must leave
-- query and insert behavior unchanged. Roll back to preserve REINDEX input.
BEGIN;
DELETE FROM lmi_research.models WHERE name='fixture';
SET lmi.probes=1;
SELECT learned_check(ARRAY[1,5,2]);
ROLLBACK;
SELECT learned_check(ARRAY[1,5,2,3]);

-- SQL filtering happens after candidate generation. A predicate can
-- underfill one probe, but may never return a nonqualifying tuple.
SET lmi.probes=1;
DO $$
DECLARE n int;
BEGIN
    SELECT count(*) INTO n FROM
      (SELECT * FROM learned WHERE id=3 ORDER BY embedding <=> '[1,0]' LIMIT 1) q;
    -- id=3 has a primary-key exact path; verify underfill using a residual
    -- expression with no matching key index.
    SELECT count(*) INTO n FROM
      (SELECT * FROM learned WHERE id+0=3 ORDER BY embedding <=> '[1,0]' LIMIT 1) q;
    IF n <> 0 THEN RAISE EXCEPTION 'selective LMI path did not underfill'; END IF;
END
$$;
SET lmi.probes=2;
DO $$
BEGIN
    BEGIN
        CREATE INDEX learned_bad ON learned USING lmi (embedding lmi_research.lmi_cosine_ops)
          WITH (lists=3,model_name='fixture');
        RAISE EXCEPTION 'incompatible model unexpectedly accepted';
    EXCEPTION WHEN invalid_parameter_value THEN NULL;
    END;
END
$$;

-- In one backend, establish a hit, rebuild with a different unpinned model,
-- see new bucket assignments, then roll back to the original generation.
SET lmi.cache_model=on;
SET lmi.profile=on;
SET lmi.probes=1;
SELECT learned_check(ARRAY[1,5,2]);
SELECT learned_check(ARRAY[1,5,2]);
BEGIN;
UPDATE lmi_research.models SET payload=set_byte(payload,59,64) WHERE name='fixture';
REINDEX INDEX learned_idx;
SELECT learned_check(ARRAY[1,5,2,3]);
ROLLBACK;
SELECT learned_check(ARRAY[1,5,2]);
SET lmi.cache_model=off;
SET lmi.profile=off;
