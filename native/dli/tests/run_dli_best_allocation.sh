#!/usr/bin/env bash
# Compare E1 to an untouched reference binary, then validate the incremental
# population counter through the same Generic WAL recovery as the postings.
set -euo pipefail
reference=$(realpath "$1")
runtime=$(realpath "$2")
python=$(realpath -s "$3")
root=$(cd -- "$(dirname -- "$0")/../../.." && pwd)
work=$(mktemp -d /var/tmp/dli-best-allocation.XXXXXXXX)
echo "Allocation evidence: $work"
cd "$root"
export PGDATABASE=postgres

start() { "$bin/pg_ctl" -D "$db" -l "$directory/server.log" -o "-h '' -k $PGHOST -c autovacuum=off" -w start; }
stop() { "$bin/pg_ctl" -D "$db" -m "$1" -w stop; }
trap 'if [[ -n ${db:-} && -e "$db/postmaster.pid" ]]; then stop fast; fi' EXIT
init() {
    local selected=$1
    directory="$work/$2"
    db="$directory/db"
    export PGHOST="$directory/socket"
    export LD_LIBRARY_PATH="$selected/extra-libs:$selected/usr/lib/x86_64-linux-gnu"
    bin="$selected/usr/lib/postgresql/18/bin"
    mkdir -m 700 -p "$PGHOST"
    "$bin/initdb" -D "$db" -L "$selected/usr/share/postgresql/18" --no-locale -E UTF8 \
        --auth-local=trust --auth-host=reject > "$directory/initdb.log"
    psql=("$bin/psql" -X -v ON_ERROR_STOP=1)
    start
}
check() { "$python" -m native.dli.tests.dli_best_allocation "$@"; }

init "$reference" reference
check setup-control
"${psql[@]}" -c 'VACUUM (INDEX_CLEANUP ON) live'
check check-control > "$work/reference.json"
stop fast
init "$runtime" new_e1
check setup-control
"${psql[@]}" -c 'VACUUM (INDEX_CLEANUP ON) live'
check check-control > "$work/default.json"
cmp "$work/reference.json" "$work/default.json"
stop fast

init "$runtime" tracked
check setup-tracked
check check-proportional > "$work/before_vacuum.json"
"${psql[@]}" -c CHECKPOINT
PGAPPNAME=dli_best_allocation_fault PGOPTIONS='-c dli_reclaim_test.pause=vacuum' \
    "${psql[@]}" -c 'VACUUM (INDEX_CLEANUP ON) live' > "$work/fault.log" 2>&1 &
vacuum=$!
ready=false
for _ in $(seq 1 300); do
    if [[ $("${psql[@]}" -Atc "SELECT count(*) FROM pg_stat_activity
                      WHERE application_name='dli_best_allocation_fault' AND wait_event_type='Extension'") == 1 ]]; then
        ready=true
        break
    fi
    if ! kill -0 "$vacuum" 2>/dev/null; then break; fi
    sleep .05
done
if [[ "$ready" != true ]]; then cat "$work/fault.log"; exit 1; fi
"${psql[@]}" -c 'INSERT INTO allocation_flush VALUES (1)'
stop immediate
if wait "$vacuum"; then echo 'expected interrupted VACUUM'; exit 1; fi
start
check check-proportional > "$work/recovered.json"
"${psql[@]}" -c 'VACUUM (INDEX_CLEANUP ON) live'
check check-proportional > "$work/post_vacuum.json"
cmp "$work/recovered.json" "$work/post_vacuum.json"
echo 'PASS: E1-off evidence is byte-identical, and proportional work matches control before VACUUM and after Generic WAL recovery'
