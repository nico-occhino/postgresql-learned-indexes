#!/usr/bin/env bash
# Use a disposable PostgreSQL 18 runtime and its matching server headers.
set -euo pipefail
umask 077
runtime=$(realpath "$1")
python=$(realpath -s "$2")
here=$(cd -- "$(dirname -- "$0")" && pwd)
work=$(mktemp -d /var/tmp/dli-best-cleanup.XXXXXXXX)
bin="$runtime/usr/lib/postgresql/18/bin"
lib="$runtime/usr/include/postgresql"
export LD_LIBRARY_PATH="$runtime/extra-libs:$runtime/usr/lib/x86_64-linux-gnu"
export PGHOST="$work/socket" PGDATABASE=postgres PYTHONPATH="$here/../../.."
mkdir -m 700 "$PGHOST"
gcc -O2 -Wall -Werror -fPIC -shared -I"$lib/18/server" -I"$lib/internal" \
    "$here/hold_heap_audit_pins.c" -o "$work/pin.so"
"$bin/initdb" -D "$work/db" -L "$runtime/usr/share/postgresql/18" --no-locale -E UTF8 \
    --auth-local=trust --auth-host=reject > "$work/initdb.log"
"$bin/pg_ctl" -D "$work/db" -l "$work/server.log" -o "-h '' -k $PGHOST -c autovacuum=off" -w start
trap '"$bin/pg_ctl" -D "$work/db" -m fast -w stop' EXIT
echo "Cleanup regression evidence: $work"
"$python" "$here/dli_best_cleanup.py" "$work" | tee "$work/test.log"
