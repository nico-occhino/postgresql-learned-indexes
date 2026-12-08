#!/usr/bin/env bash
# Task 4.3 cleanup pin test on the sealed Task 4.3 runtime (runtime/{bin,lib,include,share}).
#   bash native/dli/tests/run_task43_cleanup_pins.sh RUNTIME_DIR PYTHON WORK_DIR
set -euo pipefail
runtime=$(realpath "$1"); python=$(realpath -s "$2"); work=$(realpath -m "$3")
here=$(cd -- "$(dirname -- "$0")" && pwd)
mkdir "$work"
export LD_LIBRARY_PATH="$runtime/lib" PGHOST="$work/s" PGDATABASE=postgres PYTHONPATH="$here/../../.."
mkdir -m 700 "$PGHOST"
gcc -O2 -Wall -Werror -fPIC -shared -I"$runtime/include/postgresql/server" -I"$runtime/include/postgresql/internal" \
    "$here/hold_heap_audit_pins.c" -o "$work/pin.so"
"$runtime/bin/initdb" -D "$work/db" -L "$runtime/share/postgresql" --no-locale -E UTF8 \
    --auth-local=trust --auth-host=reject > "$work/initdb.log"
"$runtime/bin/pg_ctl" -D "$work/db" -l "$work/server.log" -o "-h '' -k $PGHOST -c autovacuum=off" -w start
trap '"$runtime/bin/pg_ctl" -D "$work/db" -m fast -w stop' EXIT
"$python" -m native.dli.tests.task43_cleanup_pins "$work" | tee "$work/test.log"
