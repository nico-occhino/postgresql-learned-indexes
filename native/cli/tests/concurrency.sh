# Sourced by the disposable WSL runner after the recovery fixture.
# An older snapshot has not even opened the heap when the indexed key changes.
"${cli_native[@]}" >cli-retained-snapshot.log 2>&1 <<'SQL' &
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT pg_current_snapshot();
\! touch cli-retained-ready
\! timeout 35 bash -c 'until [[ -f cli-retained-read ]]; do sleep .03; done'
SET LOCAL cli.search_budget=1;
SELECT cli_assert(ARRAY[9,8]);
COMMIT;
SQL
cli_old_reader=$!
timeout 25 bash -c 'until [[ -f cli-retained-ready ]]; do sleep .03; done'
"${cli_native[@]}" >cli-concurrency.log 2>&1 <<'SQL'
UPDATE cli_items SET embedding='[1,0.4]' WHERE id=8;
VACUUM (INDEX_CLEANUP ON, TRUNCATE OFF) cli_items;
DO $$
DECLARE token text := cli_research.maintenance_prepare('cli_items_idx');
BEGIN
    IF cli_shrink(token) IS DISTINCT FROM 'deferred_invisible' THEN
        RAISE EXCEPTION 'CLI failed to defer with an old snapshot retaining a TID';
    END IF;
END
$$;
SELECT cli_generation_assert(3);
SQL
touch cli-retained-read
wait "$cli_old_reader"
"${cli_native[@]}" -c 'VACUUM (INDEX_CLEANUP ON, TRUNCATE OFF) cli_items' >>cli-concurrency.log

cli_concurrent_model=$(python3 -c 'import struct; print(struct.pack("<4s3I15f",b"LMI1",2,2,3,1,0,0,1,0,0, 0,1,2,0,3,0, 0,0,0).hex())')
"${cli_native[@]}" -v model="$cli_concurrent_model" >>cli-concurrency.log 2>&1 <<'SQL'
ALTER TABLE cli_test_model ADD COLUMN concurrent bytea;
UPDATE cli_test_model SET concurrent=decode(:'model','hex');
CREATE FUNCTION cli_grow(token text) RETURNS text LANGUAGE sql AS $$
    SELECT cli_research.maintenance_publish('cli_items_idx', token,
             (SELECT concurrent FROM cli_test_model), ARRAY[1,2,3]::bigint[], ARRAY[2]::bigint[], false)
$$;
SQL
cli_token=$("${cli_native[@]}" -Atc "SELECT cli_research.maintenance_prepare('cli_items_idx')")

# An admitted search holds the old graph. The prepared statement repeats
# within the same transaction while the publisher is waiting for the lock.
"${cli_native[@]}" >cli-admitted-search.log 2>&1 <<'SQL' &
BEGIN ISOLATION LEVEL REPEATABLE READ;
SET LOCAL cli.search_budget=1;
SET LOCAL cli.trace_search=on;
SET LOCAL enable_seqscan=off;
PREPARE old_search(halfvec) AS
    SELECT ARRAY(SELECT id FROM cli_items ORDER BY embedding <=> $1) = ARRAY[9,8] AS matches;
EXECUTE old_search('[1,0]') \gset
\if :matches
\else
  SELECT 1/0;
\endif
\! touch cli-admitted-ready
\! timeout 35 bash -c 'until [[ -f cli-admitted-release ]]; do sleep .03; done'
EXECUTE old_search('[1,0]') \gset
\if :matches
\else
  SELECT 1/0;
\endif
COMMIT;
SQL
cli_admitted=$!
timeout 25 bash -c 'until [[ -f cli-admitted-ready ]]; do sleep .03; done'

"${cli_native[@]}" -v token="$cli_token" >cli-concurrent-publication.log 2>&1 <<'SQL' &
SET application_name='cli-publisher';
BEGIN;
SELECT cli_grow(:'token') = 'published' AS published \gset
\if :published
\else
  SELECT 1/0;
\endif
\! touch cli-update-open
\! timeout 35 bash -c 'until [[ -f cli-publisher-release ]]; do sleep .03; done'
COMMIT;
SQL
cli_publisher=$!
cli_wait_for "EXISTS (SELECT 1 FROM pg_locks JOIN pg_stat_activity USING (pid) WHERE application_name='cli-publisher' AND relation='cli_items_idx'::regclass AND mode='AccessExclusiveLock' AND NOT granted)"
touch cli-admitted-release
wait "$cli_admitted"
timeout 25 bash -c 'until [[ -f cli-update-open ]]; do sleep .03; done'
grep -F 'generation=3 logits=2' cli-admitted-search.log

# The selector row has changed in the publisher's transaction but is
# uncommitted. A later reader and writer must wait outside that graph.
"${cli_native[@]}" >cli-queued-search.log 2>&1 <<'SQL' &
SET application_name='cli-queued-search';
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT pg_current_snapshot();
SET LOCAL cli.search_budget=1;
SET LOCAL cli.trace_search=on;
SELECT cli_assert(ARRAY[9,8]);
COMMIT;
SQL
cli_queued_reader=$!
"${cli_native[@]}" >cli-queued-insert.log 2>&1 <<'SQL' &
SET application_name='cli-queued-insert';
INSERT INTO cli_items VALUES (10, '[1,0.0625]', 0);
SQL
cli_queued_writer=$!
cli_wait_for "EXISTS (SELECT 1 FROM pg_locks JOIN pg_stat_activity USING (pid) WHERE application_name='cli-queued-search' AND relation='cli_items_idx'::regclass AND mode='AccessShareLock' AND NOT granted)"
cli_wait_for "EXISTS (SELECT 1 FROM pg_locks JOIN pg_stat_activity USING (pid) WHERE application_name='cli-queued-insert' AND relation='cli_items'::regclass AND mode='RowExclusiveLock' AND NOT granted)"
if "${cli_native[@]}" >cli-queued-vacuum.log 2>&1 <<'SQL'
\set VERBOSITY verbose
SET lock_timeout='200ms';
VACUUM (INDEX_CLEANUP ON, TRUNCATE OFF) cli_items;
SQL
then
    echo 'CLI fixture expected VACUUM to time out during publication' >&2
    exit 1
fi
grep -F '55P03' cli-queued-vacuum.log
touch cli-publisher-release
wait "$cli_publisher"
wait "$cli_queued_reader"
wait "$cli_queued_writer"
grep -F 'generation=4 logits=3' cli-queued-search.log

"${cli_native[@]}" >>cli-concurrency.log 2>&1 <<'SQL'
SELECT cli_generation_assert(4);
SET cli.search_budget=1;
SET cli.trace_search=on;
SELECT cli_assert(ARRAY[10,9,8]);
SET cli.search_budget=100;
SELECT cli_assert(ARRAY[10,9,8,6,2,5,4,3]);
SELECT cli_research.maintenance_prepare('cli_items_idx') IS NOT NULL;
SQL
grep -F 'generation=4 logits=3 buckets=1 slots=3 tombstones=0 visibility_probes=3 scored=3' cli-concurrency.log
echo 'PASS: CLI prepared search, deferred publication with older snapshot and queued search/insert across selector commit'
