#!/usr/bin/env bash
# Use a pinned runtime from the native harness and a fresh local scratch root.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
runtime=$(realpath "$1")
inputs=$(realpath "$2")
out=$(realpath -m "$3")
python=$4
mkdir "$out"
cd "$out"
export LD_LIBRARY_PATH="$runtime/usr/lib/x86_64-linux-gnu"
bin="$runtime/usr/lib/postgresql/18/bin"
share="$runtime/usr/share/postgresql/18"
"$bin/postgres" --version | tee runtime.txt
mkdir -m 700 socket
ln -s -- "$inputs/corpus.copy" "$inputs/queries.copy" .
(cd "$inputs" && sha256sum -c ARTIFACTS.SHA256)
"$bin/initdb" -D db -L "$share" --no-locale --encoding=UTF8 --auth-local=trust --auth-host=reject >/dev/null
trap 'if [[ -f db/postmaster.pid ]]; then "$bin/pg_ctl" -D db -m fast -w stop; fi' EXIT
"$bin/pg_ctl" -D db -l server.log -o "-h '' -k $out/socket -c shared_buffers=2GB -c autovacuum=off" -w start
"$bin/psql" -X -h "$out/socket" -d postgres -v ON_ERROR_STOP=1 -f "$here/temporal300k_exact.sql" 2>&1 | tee exact.log
OPENBLAS_NUM_THREADS=2 "$python" "$here/validate_temporal300k_exact.py" "$inputs" "$out"
sha256sum runtime.txt exact_results.jsonl exact_plans.jsonl exact_validation.json exact.log > ARTIFACTS.SHA256
sha256sum -c ARTIFACTS.SHA256
