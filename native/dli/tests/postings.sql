CREATE FUNCTION dli_fixture_seal(regclass,bigint,integer,bytea,tid[],halfvec[])
RETURNS bigint AS '$libdir/vector','dli_test_seal_postings' LANGUAGE C STRICT;
CREATE FUNCTION dli_fixture_scores(regclass,bigint,integer,bytea,bigint,halfvec)
RETURNS TABLE(heap_tid tid, score double precision)
AS '$libdir/vector','dli_test_score_postings' LANGUAGE C STRICT;

-- Distinct pinned fixture models, parsed by PostgreSQL on the ordinary v5
-- control index. The sealed chains below use their independent identities.
INSERT INTO lmi_research.models VALUES
('posting-a', decode('4c4d4931000300000100000002000000'||repeat('00',3092),'hex'));
INSERT INTO lmi_research.models SELECT 'posting-b',
    set_byte(payload, octet_length(payload)-1, 1)
FROM lmi_research.models WHERE name='posting-a';
CREATE TABLE posting_heap(id int PRIMARY KEY, v halfvec(768) NOT NULL);
INSERT INTO posting_heap
SELECT i, (ARRAY[1.0,i/100.0]::float8[] || array_fill(0::float8, ARRAY[766]))::halfvec
FROM generate_series(1,24) AS i;
CREATE INDEX posting_idx ON posting_heap
USING dli(v dli_research.dli_halfvec_cosine_ops)
WITH(lists=2,model_name='posting-a');

CREATE TABLE posting_roots(level int PRIMARY KEY, component bigint NOT NULL,
    bucket int NOT NULL, model bytea NOT NULL, root bigint NOT NULL);
INSERT INTO posting_roots
SELECT 1,101,0,digest,
    dli_fixture_seal('posting_idx',101,0,digest,array_agg(ctid ORDER BY id),array_agg(v ORDER BY id))
FROM posting_heap, (SELECT sha256(payload) AS digest FROM lmi_research.models WHERE name='posting-a') s
WHERE id<=12 GROUP BY digest;
INSERT INTO posting_roots
SELECT 2,102,1,digest,
    dli_fixture_seal('posting_idx',102,1,digest,array_agg(ctid ORDER BY id),array_agg(v ORDER BY id))
FROM posting_heap, (SELECT sha256(payload) AS digest FROM lmi_research.models WHERE name='posting-b') s
WHERE id>12 GROUP BY digest;

CREATE FUNCTION posting_check() RETURNS void LANGUAGE plpgsql AS $$
DECLARE
    q halfvec := (ARRAY[1.]::float8[] || array_fill(0::float8, ARRAY[767]))::halfvec;
    expected_ids int[];
    actual_ids int[];
    scores_equal bool;
BEGIN
    SELECT array_agg(id ORDER BY v <=> q,id) INTO expected_ids FROM posting_heap;
    SELECT array_agg(h.id ORDER BY s.score,h.id), bool_and(s.score = (h.v <=> q))
    INTO actual_ids,scores_equal
    FROM posting_roots r
    CROSS JOIN LATERAL dli_fixture_scores('posting_idx',r.component,r.bucket,r.model,r.root,q) s
    JOIN posting_heap h ON h.ctid=s.heap_tid;
    IF actual_ids IS DISTINCT FROM expected_ids OR scores_equal IS DISTINCT FROM true THEN
        RAISE EXCEPTION 'sealed posting scores or TIDs diverged from heap order';
    END IF;
END $$;

SELECT posting_check();
CHECKPOINT;
-- This fixed fixture allocates three adjacent pages for each 12-entry
-- halfvec(768) chain. Capture all pages, not just the selected root.
CREATE TABLE posting_preserved AS
SELECT root,component,model,sha256(pg_read_binary_file(
    pg_relation_filepath('posting_idx'), (root-2)*8192, 3*8192)) AS page_digest
FROM posting_roots WHERE level=2;

BEGIN;
UPDATE posting_roots
SET component=103, root=(SELECT dli_fixture_seal('posting_idx',103,0,
    posting_roots.model,array_agg(ctid ORDER BY id),array_agg(v ORDER BY id))
    FROM posting_heap WHERE id<=12)
WHERE level=1;
SELECT posting_check();
COMMIT;
CHECKPOINT;
CREATE FUNCTION posting_check_preserved() RETURNS void LANGUAGE plpgsql AS $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM posting_roots r JOIN posting_preserved b USING(root,component,model)
    WHERE r.level=2 AND b.page_digest=sha256(pg_read_binary_file(
        pg_relation_filepath('posting_idx'), (r.root-2)*8192, 3*8192))
  ) THEN
    RAISE EXCEPTION 'untouched posting chain changed its identity or page bytes';
  END IF;
END $$;
SELECT posting_check_preserved();

-- Reading a valid root under another component or model must fail closed.
DO $$
DECLARE
  r posting_roots%ROWTYPE;
  q halfvec := (ARRAY[1.]::float8[] || array_fill(0::float8, ARRAY[767]))::halfvec;
BEGIN
  SELECT * INTO STRICT r FROM posting_roots WHERE level=2;
  BEGIN
    PERFORM * FROM dli_fixture_scores('posting_idx',101,r.bucket,r.model,r.root,q);
    RAISE EXCEPTION 'mixed component accepted';
  EXCEPTION WHEN index_corrupted THEN NULL;
  END;
  BEGIN
    PERFORM * FROM dli_fixture_scores('posting_idx',r.component,r.bucket,
        (SELECT model FROM posting_roots WHERE level=1),r.root,q);
    RAISE EXCEPTION 'mixed router digest accepted';
  EXCEPTION WHEN index_corrupted THEN NULL;
  END;
END $$;
