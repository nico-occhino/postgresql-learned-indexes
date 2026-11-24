#!/usr/bin/env bash
# Pass a disposable runtime compiled with DLI_RECLAIM_TEST_BUILD=1.
set -euo pipefail
umask 077
runtime=$(realpath "$1")
drained=false
anchors=false
metadata=false
if [[ ${2:-} == --drained-buffer ]]; then drained=true; fi
if [[ ${2:-} == --buffer-anchors ]]; then drained=true; anchors=true; fi
if [[ ${2:-} == --metadata ]]; then drained=true; anchors=true; metadata=true; fi
here=$(cd -- "$(dirname -- "$0")" && pwd)
work=$(mktemp -d "${TMPDIR:-/var/tmp}/dli-recycle-faults.XXXXXXXX")
echo "Recycling evidence: $work"
# The offline compute runtime puts transitive PostgreSQL dependencies in
# extra-libs. Local packages may supply them in the ordinary library tree.
export LD_LIBRARY_PATH="$runtime/extra-libs:$runtime/usr/lib/x86_64-linux-gnu"
export PGHOST="$work/socket" PGDATABASE=postgres
bin="$runtime/usr/lib/postgresql/18/bin"
mkdir -m 700 "$PGHOST"
"$bin/initdb" -D "$work/db" -L "$runtime/usr/share/postgresql/18" --no-locale --encoding=UTF8 \
    --auth-local=trust --auth-host=reject > "$work/initdb.log"
start() { "$bin/pg_ctl" -D "$work/db" -l "$work/server.log" -o "-h '' -k $PGHOST" -w start; }
stop() { "$bin/pg_ctl" -D "$work/db" -m "$1" -w stop; }
trap 'if [[ -e "$work/db/postmaster.pid" ]]; then stop fast; fi' EXIT
start
psql=("$bin/psql" -X -v ON_ERROR_STOP=1)
"${psql[@]}" -v drained_buffer="$drained" -v buffer_anchors="$anchors" -v metadata="$metadata" -f "$here/recycle_postings.sql" > "$work/setup.log"

check_before_retry() {
    "${psql[@]}" -At -c "SELECT 1 / (
        (recycle_check(3,15000)->>'reusable_pages')::int =
        (SELECT (census->>'reusable_pages')::int FROM recycle_prior))::int" \
        -c "SELECT 1 / (sha256(pg_read_binary_file(pg_relation_filepath('recycle_index'),0,bytes))=hash)::int
            FROM recycle_fallback"
}

crash_at() {
    local stage=$1
    shift
    PGAPPNAME=dli_recycle_fault PGOPTIONS="-c dli_reclaim_test.pause=$stage" \
        "${psql[@]}" "$@" > "$work/fault-$stage.log" 2>&1 &
    local publisher=$!
    local blocked=false
    for _ in $(seq 1 300); do
        if [[ $("${psql[@]}" -Atc "SELECT count(*) FROM pg_stat_activity
                       WHERE application_name='dli_recycle_fault' AND wait_event_type='Extension'") == 1 ]]; then
            blocked=true
            break
        fi
        if ! kill -0 "$publisher" 2>/dev/null; then break; fi
        sleep 0.05
    done
    if [[ "$blocked" == false ]]; then
        cat "$work/fault-$stage.log"
        echo "fault injection did not stop at $stage" >&2
        return 1
    fi
    # The unrelated synchronous transaction flushes all earlier WAL,
    # including any physical overwrite or catalog reservation records.
    "${psql[@]}" -c 'SET synchronous_commit=on' -c 'INSERT INTO recycle_flush VALUES (1)' >/dev/null
    stop immediate
    if wait "$publisher"; then
        echo "expected interrupted session at $stage" >&2
        return 1
    fi
    start
    echo "PASS: flushed WAL crash at $stage"
}

# Reopen committed retirement before any attempted reservation.
stop immediate
start
check_before_retry

# Interrupt an append-only multi-page chain after its tail entered WAL.
# Existing free grants and the current selector must survive unchanged.
"${psql[@]}" -c 'ALTER INDEX recycle_index SET (recycle_metadata=false, recycle_buffer_anchors=false, recycle_drained_buffer=false, recycle_postings=false)'
crash_at append_chain_tail_wal -c "SELECT dli_research.compact_temporal('recycle_index')"
check_before_retry
"${psql[@]}" -c "ALTER INDEX recycle_index SET (recycle_postings=true, recycle_drained_buffer=$drained, recycle_buffer_anchors=$anchors, recycle_metadata=$metadata)"

for stage in before_reservation reservation_write after_reservation page_image page_wal \
             before_selector before_retirement after_retirement; do
    crash_at "$stage" -c "SELECT dli_research.compact_temporal('recycle_index')"
    check_before_retry
done
if [[ $drained == true ]]; then
    crash_at drained_buffer_page_wal -c "SELECT dli_research.compact_temporal('recycle_index')"
    check_before_retry
fi
if [[ $anchors == true ]]; then
    crash_at drained_buffer_anchor_wal -c "SELECT dli_research.compact_temporal('recycle_index')"
    check_before_retry
fi
if [[ $metadata == true ]]; then
    crash_at retired_metadata_page_wal -c "SELECT dli_research.compact_temporal('recycle_index')"
    check_before_retry
fi
"${psql[@]}" > "$work/forged-pool.log" <<'SQL'
DO $$
BEGIN
    BEGIN
        INSERT INTO dli_research.temporal_posting_pool
        SELECT 'recycle_index'::regclass, pg_relation_filenode('recycle_index'),
               (e.event->>'model_root')::bigint, (e.event->>'model_root')::bigint+1,
               4611686018427387904, 3, '3'::xid8
        FROM recycle_events e WHERE (event->>'generation')::int=3;
        BEGIN
            PERFORM dli_research.temporal_page_census('recycle_index');
            RAISE EXCEPTION 'census accepted a protected model page';
        EXCEPTION WHEN index_corrupted THEN NULL;
        END;
        BEGIN
            PERFORM dli_research.compact_temporal('recycle_index');
            RAISE EXCEPTION 'allocator accepted a protected model page';
        EXCEPTION WHEN index_corrupted THEN NULL;
        END;
        RAISE EXCEPTION USING ERRCODE='P1234', MESSAGE='rollback the forged grant';
    EXCEPTION WHEN SQLSTATE 'P1234' THEN NULL;
    END;
END $$;
SQL
check_before_retry

# Keep a named index scan's lock until its transaction commits. A second
# publisher must wait before it can reserve or overwrite anything.
"${psql[@]}" > "$work/reader-barrier.log" 2>&1 <<SQL &
BEGIN;
SET LOCAL enable_seqscan=off;
SELECT id FROM recycle_heap ORDER BY v <=> '[1,0.2,0.1]' LIMIT 1;
\! touch '$work/reader-locked'
\! timeout 30 bash -c 'until test -f "$work/reader-released"; do sleep .05; done'
COMMIT;
SQL
reader=$!
timeout 30 bash -c 'until test -f "$1/reader-locked"; do sleep .05; done' _ "$work"
PGAPPNAME=dli_recycle_waiter "${psql[@]}" > "$work/reader-waiter.log" 2>&1 \
    -c "BEGIN; SELECT dli_research.compact_temporal('recycle_index'); ROLLBACK;" &
waiter=$!
for _ in $(seq 1 300); do
    if [[ $("${psql[@]}" -Atc "SELECT count(*) FROM pg_stat_activity a JOIN pg_locks l ON l.pid=a.pid
        WHERE a.application_name='dli_recycle_waiter' AND l.relation='recycle_index'::regclass
        AND l.mode='AccessExclusiveLock' AND NOT l.granted") == 1 ]]; then
        touch "$work/reader-released"
        break
    fi
    sleep .05
done
test -f "$work/reader-released"
wait "$reader" && wait "$waiter"
check_before_retry
echo 'PASS: reader index lock postpones reservation and overwrite'

# Establish the heap snapshot without taking the DLI relation lock.
# The first scan through the index happens after publication has committed.
"${psql[@]}" > "$work/older-snapshot.log" 2>&1 <<SQL &
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT count(*) FROM recycle_flush;
\! touch '$work/snapshot-started'
\! timeout 30 bash -c 'until test -f "$work/published"; do sleep .05; done'
SET LOCAL enable_seqscan=off;
SET LOCAL dli.temporal_budget=2147483647;
DO \$\$
DECLARE query_plan jsonb;
BEGIN
    EXECUTE 'EXPLAIN (FORMAT JSON) SELECT id FROM recycle_heap ORDER BY v <=> ''[1,0.2,0.1]'' LIMIT 15001'
        INTO query_plan;
    IF NOT jsonb_path_exists(query_plan,'$.**."Index Name" ? (@ == "recycle_index")') THEN
        RAISE EXCEPTION 'older snapshot did not read the named index';
    END IF;
    IF (SELECT count(*) FROM (SELECT id FROM recycle_heap ORDER BY v <=> '[1,0.2,0.1]' LIMIT 15001) s) <> 15000
       OR NOT EXISTS(SELECT 1 FROM recycle_heap WHERE id=1 AND marker=0) THEN
        RAISE EXCEPTION 'older heap snapshot lost a tuple after page reuse';
    END IF;
END \$\$;
COMMIT;
SQL
old=$!
timeout 30 bash -c 'until test -f "$1/snapshot-started"; do sleep .05; done' _ "$work"
"${psql[@]}" -At -c "DELETE FROM recycle_heap WHERE id=1" \
    -c "UPDATE recycle_heap SET marker=1 WHERE id=2" \
    -c "UPDATE recycle_heap SET v='[1,0.8,0.3]' WHERE id=3" \
    -c "INSERT INTO recycle_events SELECT dli_research.compact_temporal('recycle_index')" \
    -c "SELECT 1 / ((event->>'posting_pages_reused')::int > 0)::int
        FROM recycle_events WHERE (event->>'generation')::int=4"
touch "$work/published"
if [[ $drained == true ]]; then
    "${psql[@]}" -At -c "SELECT 1 / ((event->>'buffer_posting_pages_reused')::int > 0)::int
       FROM recycle_events WHERE (event->>'generation')::int=4"
    echo 'PASS: committed drained buffer posting pages reused'
fi
if [[ $anchors == true ]]; then
    "${psql[@]}" -At -c "SELECT 1 / ((event->>'buffer_anchor_pages_reused')::int > 0)::int
       FROM recycle_events WHERE (event->>'generation')::int=4"
    echo 'PASS: committed buffer anchor reused after WAL crash and retry'
fi
if [[ $metadata == true ]]; then
    "${psql[@]}" -At -c "SELECT 1 / ((event->>'metadata_pages_reused')::int > 0)::int
       FROM recycle_events WHERE (event->>'generation')::int=4"
    echo 'PASS: committed metadata pages reused after WAL crash and retry'
fi
wait "$old" || { cat "$work/older-snapshot.log"; exit 1; }
"${psql[@]}" -At -c 'SELECT recycle_check(4,14999)' \
    -c 'SELECT recycle_insert(15001)' \
    -c "INSERT INTO recycle_events SELECT dli_research.compact_temporal('recycle_index')"
crash_at vacuum -c 'VACUUM (INDEX_CLEANUP ON) recycle_heap'
"${psql[@]}" -At -c 'SELECT recycle_check(5,19999)' > "$work/final-census.json"
"${psql[@]}" -At -c 'SELECT event FROM recycle_events ORDER BY (event->>$$generation$$)::int' > "$work/events.jsonl"
"${psql[@]}" > "$work/tid-reuse.log" <<'SQL'
CREATE TEMP TABLE recycle_old_tids AS SELECT ctid AS old_tid FROM recycle_heap WHERE id>10 AND id<=7010 AND id%2=0;
DELETE FROM recycle_heap WHERE id>10 AND id<=7010 AND id%2=0;
VACUUM (INDEX_CLEANUP ON) recycle_heap;
INSERT INTO recycle_heap(id,v)
SELECT i,'[1,0.93,0.8]' FROM generate_series(20001,23500) i;
SELECT count(*) AS reused_tids FROM recycle_heap JOIN recycle_old_tids ON recycle_heap.ctid=old_tid WHERE id>20000 \gset
SELECT 1 / (:reused_tids::int > 0)::int;
\echo Reused heap TIDs :reused_tids
SELECT recycle_check(5,19999);
SQL
echo 'PASS: real heap TID reuse after recycled posting publication and VACUUM'
"${psql[@]}" -At -c "SELECT 1 / (sha256(pg_read_binary_file(pg_relation_filepath('recycle_index'),0,bytes))=hash)::int
                       FROM recycle_fallback" \
    -c "CREATE TABLE recycle_old_file AS SELECT pg_relation_filenode('recycle_index') AS file" \
    -c 'REINDEX INDEX recycle_index' \
    -c "SELECT 1 / (pg_relation_filenode('recycle_index') <> file)::int FROM recycle_old_file" \
    -c "SELECT 1 / ((recycle_check(1,19999)->>'reusable_pages')::int=0)::int"
echo 'PASS: allocated posting blocks, committed retirement, protected roots, older snapshot, VACUUM, REINDEX and recovery'

# Force a partial extent by reserving a small replacement after VACUUM
# depleted a much larger committed level. Its metadata split must roll back.
"${psql[@]}" > "$work/split-setup.log" <<'SQL'
SELECT dli_research.compact_temporal('recycle_index',
   decode('4c4d493103000000010000000a000000'||repeat('00',4*(4+2*10)),'hex'));
SELECT recycle_insert(30001);
SELECT dli_research.compact_temporal('recycle_index');
DELETE FROM recycle_heap WHERE id NOT IN (SELECT id FROM recycle_heap ORDER BY id LIMIT 1000);
VACUUM (INDEX_CLEANUP ON) recycle_heap;
SELECT recycle_insert(35001);
CREATE TABLE recycle_split_prior AS
SELECT first_block,end_block,retired_component,retired_generation
FROM dli_research.temporal_posting_pool WHERE physical_file=pg_relation_filenode('recycle_index')
ORDER BY first_block;
SELECT 1 / ((SELECT end_block-first_block FROM recycle_split_prior ORDER BY first_block LIMIT 1) > 12)::int;
SELECT recycle_check(3,6000);
SQL
crash_at after_reservation -c "SELECT dli_research.compact_temporal('recycle_index')"
"${psql[@]}" > "$work/split-validation.log" <<'SQL'
WITH current_grants AS (
   SELECT first_block,end_block,retired_component,retired_generation
   FROM dli_research.temporal_posting_pool WHERE physical_file=pg_relation_filenode('recycle_index')
)
SELECT 1 / ((SELECT jsonb_agg(to_jsonb(current_grants) ORDER BY first_block) FROM current_grants)
     IS NOT DISTINCT FROM
    (SELECT jsonb_agg(to_jsonb(recycle_split_prior) ORDER BY first_block) FROM recycle_split_prior))::int;
SELECT recycle_check(3,6000);
CREATE TABLE recycle_split_publication AS SELECT dli_research.compact_temporal('recycle_index') AS event;
SELECT 1 / ((event->>'posting_pages_reused')::int > 0)::int FROM recycle_split_publication;
SELECT 1 / (EXISTS (
    SELECT FROM dli_research.temporal_posting_pool p JOIN recycle_split_prior original
       ON p.end_block=original.end_block AND p.retired_component=original.retired_component
    WHERE p.physical_file=pg_relation_filenode('recycle_index') AND p.first_block>original.first_block
))::int;
SELECT recycle_check(4,6000);
SQL
echo 'PASS: partly consumed extent restored on rollback and split after retry'
