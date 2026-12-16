#!/usr/bin/env bash
# Exercises threshold rewrite after standard PostgreSQL MVCC cleanup.
set -euo pipefail
runtime=$(realpath "$1")
here=$(cd -- "$(dirname -- "$0")" && pwd)
work=$(mktemp -d /var/tmp/dli-best-vacuum.XXXXXXXX)
export LD_LIBRARY_PATH="$runtime/extra-libs:$runtime/usr/lib/x86_64-linux-gnu"
export PGHOST="$work/socket" PGDATABASE=postgres
bin="$runtime/usr/lib/postgresql/18/bin"
mkdir -m 700 "$PGHOST"
"$bin/initdb" -D "$work/db" -L "$runtime/usr/share/postgresql/18" --no-locale -E UTF8 \
    --auth-local=trust --auth-host=reject > "$work/initdb.log"
start() { "$bin/pg_ctl" -D "$work/db" -l "$work/server.log" -o "-h '' -k $PGHOST -c autovacuum=off" -w start; }
stop() { "$bin/pg_ctl" -D "$work/db" -m "$1" -w stop; }
trap 'if [[ -e "$work/db/postmaster.pid" ]]; then stop fast; fi' EXIT
start
echo "Threshold rebuild evidence: $work"
psql=("$bin/psql" -X -v ON_ERROR_STOP=1)
"${psql[@]}" -f "$here/dli_best_consolidation.sql" > "$work/regression.log" 2>&1
"${psql[@]}" >> "$work/regression.log" <<'SQL'
CREATE TABLE vacuum_flush(id int);
INSERT INTO consolidation_heap
    SELECT i, ARRAY[1.0,i/100000.0,(i%311)/1000.0]::float8[]::halfvec
    FROM generate_series(70001,70013) i;
DELETE FROM consolidation_heap WHERE id <= 14000;
VACUUM (INDEX_CLEANUP ON) consolidation_heap;
SELECT 1 / ((dli_research.vacuum_temporal('consolidation_idx')->>'published')::boolean IS FALSE)::int;
DELETE FROM consolidation_heap WHERE id=14001;
-- The delete is committed, but its slot is not yet approved for removal.
SELECT 1 / ((dli_research.vacuum_temporal('consolidation_idx')->>'published')::boolean IS FALSE)::int;
VACUUM (INDEX_CLEANUP ON) consolidation_heap;
CHECKPOINT;
SQL

status() { "${psql[@]}" -Atc "SELECT dli_research.temporal_status('consolidation_idx')->>'$1'"; }
before=$(status generation)
test "$(status buffer_entries)" = 13
PGAPPNAME=dli_best_vacuum_fault PGOPTIONS='-c dli_reclaim_test.pause=before_selector' \
    "${psql[@]}" -c "SELECT dli_research.vacuum_temporal('consolidation_idx')" > "$work/fault.log" 2>&1 &
publisher=$!
ready=false
for _ in $(seq 1 300); do
    if [[ $("${psql[@]}" -Atc "SELECT count(*) FROM pg_stat_activity
                      WHERE application_name='dli_best_vacuum_fault' AND wait_event_type='Extension'") == 1 ]]; then
        ready=true
        break
    fi
    if ! kill -0 "$publisher" 2>/dev/null; then break; fi
    sleep .05
done
if [[ "$ready" != true ]]; then cat "$work/fault.log"; exit 1; fi
"${psql[@]}" -c 'INSERT INTO vacuum_flush VALUES (1)' >> "$work/regression.log"
stop immediate
if wait "$publisher"; then echo 'expected interrupted threshold rebuild'; exit 1; fi
start
test "$before" = "$(status generation)"
test "$(status buffer_entries)" = 13
"${psql[@]}" -c 'SELECT consolidation_check(56012)' >> "$work/regression.log"
"${psql[@]}" >> "$work/regression.log" <<'SQL'
DO $$
DECLARE event jsonb := dli_research.vacuum_temporal('consolidation_idx');
BEGIN
    IF (event->>'target_level')::int <> 2 OR (event->>'entries')::int <> 55999
       OR (event->>'assigned')::int <> 0 OR NOT (event->>'model_reused')::boolean THEN
        RAISE EXCEPTION 'unexpected vacuum rewrite: %', event;
    END IF;
END $$;
SQL
test "$(status generation)" = "$((before + 1))"
test "$(status buffer_entries)" = 13
stop immediate
start
"${psql[@]}" -c 'SELECT consolidation_check(56012)' >> "$work/regression.log"
"${psql[@]}" -c "SELECT 1/((dli_research.vacuum_temporal('consolidation_idx')->>'published')::boolean IS FALSE)::int" >> "$work/regression.log"
echo 'PASS: strict 20% threshold, MVCC-approved deletion, preserved buffer, interrupted and committed rebuild recovery'
