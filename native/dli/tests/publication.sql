CREATE FUNCTION dli_fixture_stage(regclass,bigint) RETURNS bigint
AS '$libdir/vector','dli_test_stage_stamp' LANGUAGE C STRICT;
CREATE FUNCTION dli_fixture_current(regclass,regclass) RETURNS bigint
AS '$libdir/vector','dli_test_current_stamp' LANGUAGE C STRICT;
CREATE FUNCTION dli_fixture_validate(regclass,bigint,bigint) RETURNS void
AS '$libdir/vector','dli_test_validate_stamp' LANGUAGE C STRICT;

CREATE TABLE publication_heap(id int PRIMARY KEY, v halfvec(2));
CREATE INDEX publication_idx ON publication_heap
USING dli(v dli_research.dli_halfvec_cosine_ops)
WITH(lists=2,model_name='fixture');
CREATE TABLE publication_selector(index_id oid PRIMARY KEY, generation bigint NOT NULL, root bigint NOT NULL);
INSERT INTO publication_selector VALUES
('publication_idx'::regclass,1,dli_fixture_stage('publication_idx',1));
CREATE TABLE publication_previous AS TABLE publication_selector;
CREATE TABLE publication_flush(mark integer);

CREATE FUNCTION publication_check(expected bigint) RETURNS void LANGUAGE plpgsql AS $$
DECLARE actual bigint := dli_fixture_current('publication_idx','publication_selector');
BEGIN
  IF actual IS DISTINCT FROM expected THEN
    RAISE EXCEPTION 'expected generation %, got %',expected,actual;
  END IF;
END $$;

SELECT publication_check(1);
BEGIN;
UPDATE publication_selector SET generation=2,root=dli_fixture_stage('publication_idx',2);
SELECT publication_check(2);
ROLLBACK;
SELECT publication_check(1);

DO $$
BEGIN
  BEGIN
    UPDATE publication_selector SET root=dli_fixture_stage('publication_idx',9);
    PERFORM publication_check(1);
    RAISE EXCEPTION 'mixed root and generation unexpectedly accepted';
  EXCEPTION WHEN index_corrupted THEN
    NULL;
  END;
  BEGIN
    -- Block 1 belongs to the v5 directory and lacks generation stamp bounds.
    UPDATE publication_selector SET root=1;
    PERFORM publication_check(1);
    RAISE EXCEPTION 'foreign page accepted as the generation root';
  EXCEPTION WHEN index_corrupted THEN
    NULL;
  END;
END $$;
SELECT publication_check(1);
