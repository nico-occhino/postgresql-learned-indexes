CREATE EXTENSION vector;
CREATE EXTENSION lmi VERSION '0.4';
CREATE EXTENSION dli VERSION '0.6';
ALTER EXTENSION dli UPDATE TO '0.7';

CREATE TABLE recycle_heap(id integer PRIMARY KEY, v halfvec(3) NOT NULL, marker int DEFAULT 0)
WITH (fillfactor=80, autovacuum_enabled=false);
CREATE INDEX recycle_index ON recycle_heap USING dli(v dli_research.dli_halfvec_cosine_ops)
WITH (temporal=true, recycle_postings=true);
\if :drained_buffer
ALTER INDEX recycle_index SET (recycle_drained_buffer=true);
\endif
CREATE TABLE recycle_flush(id integer);
CREATE TABLE recycle_events(event jsonb);

CREATE FUNCTION recycle_insert(n int) RETURNS void LANGUAGE sql AS $$
    INSERT INTO recycle_heap(id,v)
    SELECT i, ARRAY[1.0, i/100000.0, (i%31)/100.0]::float8[]::halfvec
    FROM generate_series(n,n+4999) i ORDER BY i;
$$;

CREATE FUNCTION recycle_check(wanted_generation int, wanted_rows int)
RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE
    census jsonb := dli_research.temporal_page_census('recycle_index');
    q halfvec := '[1,0.21,0.13]';
    query text := 'SELECT id, v <=> $1 AS distance FROM recycle_heap ORDER BY v <=> $1';
    exact float8[];
    actual float8[];
    plan jsonb;
    total bigint;
    exact_ids integer[];
    actual_ids integer[];
BEGIN
    IF (census->>'generation')::int <> wanted_generation OR
       (census->>'main_pages')::bigint * (census->>'block_bytes')::bigint <> pg_relation_size('recycle_index') OR
       (SELECT sum(value::bigint) FROM jsonb_each_text(census)
        WHERE key LIKE '%_pages' AND key <> 'main_pages') <> (census->>'main_pages')::bigint THEN
        RAISE EXCEPTION 'invalid page census %', census;
    END IF;
    PERFORM set_config('enable_seqscan','on',true);
    PERFORM set_config('enable_indexscan','off',true);
    PERFORM set_config('enable_indexonlyscan','off',true);
    PERFORM set_config('enable_bitmapscan','off',true);
    EXECUTE 'EXPLAIN (FORMAT JSON) '||query||' LIMIT 30' INTO plan USING q;
    IF NOT jsonb_path_exists(plan,'$.**."Node Type" ? (@ == "Seq Scan")') THEN
        RAISE EXCEPTION 'recycle reference did not use a sequential scan: %',plan;
    END IF;
    SELECT array_agg(id ORDER BY id) INTO exact_ids FROM recycle_heap;
    EXECUTE 'SELECT array_agg(distance ORDER BY distance) FROM ('||query||' LIMIT 30) x' INTO exact USING q;
    PERFORM set_config('enable_seqscan','off',true);
    PERFORM set_config('enable_indexscan','on',true);
    PERFORM set_config('dli.temporal_budget','2147483647',true);
    EXECUTE 'EXPLAIN (FORMAT JSON) '||query||' LIMIT 30' INTO plan USING q;
    IF NOT jsonb_path_exists(plan,'$.**."Index Name" ? (@ == "recycle_index")') THEN
        RAISE EXCEPTION 'recycle fixture did not use named DLI scan: %',plan;
    END IF;
    EXECUTE 'SELECT array_agg(distance ORDER BY distance) FROM ('||query||' LIMIT 30) x' INTO actual USING q;
    -- Compare complete ID multisets so a stale or missing tuple cannot hide
    -- behind a matching count or a tied top-30 score.
    EXECUTE 'SELECT count(*),array_agg(id ORDER BY id) FROM ('||query||' LIMIT '||(wanted_rows+1)||') x'
      INTO total,actual_ids USING q;
    IF exact IS DISTINCT FROM actual OR total <> wanted_rows OR actual_ids IS DISTINCT FROM exact_ids THEN
        RAISE EXCEPTION 'exact SQL, top-30 or live population differs after recycling';
    END IF;
    RETURN census;
END $$;

\if :buffer_anchors
ALTER EXTENSION dli UPDATE TO '0.9';
ALTER INDEX recycle_index SET (recycle_buffer_anchors=true);
\endif

\if :metadata
ALTER EXTENSION dli UPDATE TO '0.10';
ALTER INDEX recycle_index SET (recycle_metadata=true);
\endif

-- All source rows route to a single deterministic bucket. Actual training
-- parity is tested on the separately pinned real-data workload.
SELECT recycle_insert(1);
CHECKPOINT;
CREATE TABLE recycle_fallback AS
SELECT pg_relation_size('recycle_index') AS bytes,
       sha256(pg_read_binary_file(pg_relation_filepath('recycle_index'))) AS hash;
INSERT INTO recycle_events SELECT dli_research.compact_temporal('recycle_index',
   decode('4c4d493103000000010000000a000000'||repeat('00',4*(4+2*10)),'hex'));
SELECT recycle_insert(5001);
BEGIN;
INSERT INTO recycle_events SELECT dli_research.compact_temporal('recycle_index');
DO $$
DECLARE census jsonb := recycle_check(3,10000);
BEGIN
    IF (census->>'pending_retired_pages')::int <= 0 OR (census->>'reusable_pages')::int <> 0 THEN
        RAISE EXCEPTION 'retirement became eligible before top-level commit';
    END IF;
END $$;
-- A second publication in this top-level XID may see a new selector,
-- but it must skip pages retired by its own still-uncommitted selector.
SAVEPOINT further_publication;
SELECT recycle_insert(10001);
SELECT 1 / ((dli_research.compact_temporal('recycle_index')->>'posting_pages_reused')::int = 0)::int;
ROLLBACK TO further_publication;
COMMIT;
\if :drained_buffer
-- Generation 2's drained chain has component 5. Its anchor and the
-- entire generation-one fallback must remain outside the reusable pool.
SELECT 1 / (EXISTS (
    SELECT FROM dli_research.temporal_posting_pool
    WHERE retired_component=5 AND retired_generation=3
) AND NOT EXISTS (
    SELECT FROM dli_research.temporal_posting_pool WHERE retired_component=1
))::int;
\endif
\if :buffer_anchors
SELECT 1 / ((SELECT count(*) FROM dli_research.temporal_posting_pool
    WHERE buffer_anchor AND retired_component=5 AND retired_generation=3)=1)::int;
\endif
\if :metadata
SELECT 1 / ((SELECT count(*) FROM dli_research.temporal_posting_pool
    WHERE metadata_kind IN (1,2) AND retired_generation=3)=2)::int;
-- The occupied level's reused model is still reachable.
SELECT 1 / (NOT EXISTS(SELECT FROM dli_research.temporal_posting_pool WHERE metadata_kind=3))::int;
\endif
VACUUM (INDEX_CLEANUP ON) recycle_heap;
SELECT recycle_insert(10001);
CREATE TABLE recycle_prior AS SELECT recycle_check(3,15000) AS census;
DO $$
BEGIN
    IF (SELECT (census->>'reusable_pages')::int FROM recycle_prior) <= 0 THEN
        RAISE EXCEPTION 'committed retirement did not populate the free pool';
    END IF;
END $$;
