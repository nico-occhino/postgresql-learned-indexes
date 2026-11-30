#!/usr/bin/env bash
# Local resource diagnostic with an isolated PostgreSQL runtime.
set -euo pipefail
umask 077
runtime=$(realpath "$1")
corpus=$(realpath "$2")
queries=$(realpath "$3")
run=$(realpath -m "$4")
python=$(realpath -s "$5")
shift 5
here=$(cd -- "$(dirname -- "$0")/../../.." && pwd)
mkdir "$run"
export LD_LIBRARY_PATH="$runtime/extra-libs:$runtime/usr/lib/x86_64-linux-gnu"
export PYTHONPATH="$here:${PYTHONPATH:-}"
export OPENBLAS_NUM_THREADS=4 OMP_NUM_THREADS=4 PGDATABASE=postgres
export PGHOST="$run/socket" TMPDIR="$run"
bin="$runtime/usr/lib/postgresql/18/bin"
mkdir -m 700 "$PGHOST"
"$bin/initdb" -D "$run/db" -L "$runtime/usr/share/postgresql/18" \
  --no-locale --encoding=UTF8 --auth-local=trust --auth-host=reject >/dev/null
trap '"$bin/pg_ctl" -D "$run/db" -m fast -w stop' EXIT
"$bin/pg_ctl" -D "$run/db" -l "$run/server.log" \
  -o "-h '' -k $PGHOST -c shared_buffers=2GB -c autovacuum=off" -w start
"$python" -m native.dli.experiments.run_native_resource_pilot \
  "$corpus" "$queries" "$run/out" "$@" 2>&1 | tee "$run/workload.log"
(cd "$run/out" && sha256sum validation.json publications.jsonl audits.jsonl resources.jsonl \
    $(ls quality-*.jsonl 2>/dev/null) > ARTIFACTS.SHA256)
