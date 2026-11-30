#!/usr/bin/env bash
# Profile a stopped, disposable CLIP cluster with a matching instrumented build.
set -euo pipefail
src=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
runtime=$(realpath "$1")
cluster=$(realpath "$2")
if [[ $cluster != /tmp/lmi-clip-db.* || ! -f $cluster/data/PG_VERSION || -f $cluster/data/postmaster.pid ]]; then
    echo "expected a stopped scratch cluster from run_clip_wsl.sh" >&2
    exit 1
fi
logs=$(mktemp -d /tmp/lmi-clip-profile.XXXXXXXX)
mkdir -m 700 "$logs/socket"
export LD_LIBRARY_PATH="$runtime/usr/lib/x86_64-linux-gnu"
bin="$runtime/usr/lib/postgresql/18/bin"
stop() { "$bin/pg_ctl" -D "$cluster/data" -m fast -w stop; }
trap 'if test -f "$cluster/data/postmaster.pid"; then stop; fi' EXIT
"$bin/pg_ctl" -D "$cluster/data" -l "$logs/server.log" -o "-h '' -k $logs/socket" -w start
echo "Profile logs: $logs"
for type in vector halfvec; do
    "$bin/psql" -X -h "$logs/socket" -d "clip_$type" -v ON_ERROR_STOP=1 >"$logs/$type.log" 2>&1 <<'SQL'
SET enable_seqscan=off;
SET lmi.probes=32;
-- Warm the same ten query IDs before enabling instrumentation.
SELECT count(*) FROM queries q CROSS JOIN LATERAL
    (SELECT id FROM lmi_corpus ORDER BY embedding <=> q.embedding LIMIT 30) r
WHERE q.id BETWEEN 21 AND 30;
SET lmi.profile=on;
SET lmi.trace=on;
EXPLAIN (ANALYZE, BUFFERS)
SELECT count(*) FROM queries q CROSS JOIN LATERAL
    (SELECT id FROM lmi_corpus ORDER BY embedding <=> q.embedding LIMIT 30) r
WHERE q.id BETWEEN 21 AND 30;
SQL
    grep -F 'Index Scan using bench_lmi' "$logs/$type.log"
    if [[ ${3:-} == --cache-compare ]]; then
        "$bin/psql" -X -h "$logs/socket" -d "clip_$type" -v ON_ERROR_STOP=1             -f "$src/cache_compare.sql" > "$logs/$type-cache.log" 2>&1 ||
              { cat "$logs/$type-cache.log"; exit 1; }
        cat "$logs/$type-cache.log"
    fi
    for phase in model_pages decode sha256 inference bucket_rank candidate_pages_and_scoring candidate_sort; do
        test "$(grep -c "LMI phase $phase " "$logs/$type.log")" -eq 10
    done
done
