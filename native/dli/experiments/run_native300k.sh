#!/usr/bin/env bash
# Use the runtime built by the native regression and a new disposable cluster.
set -euo pipefail
umask 077
runtime=$(realpath "$1")
inputs=$(realpath "$2")
exact=$(realpath "$3")
warmup=$(realpath "$4")
run=$(realpath -m "$5")
python=$(realpath -s "$6")
shift 6
here=$(cd -- "$(dirname -- "$0")/../../.." && pwd)
mkdir "$run"
export LD_LIBRARY_PATH="$runtime/usr/lib/x86_64-linux-gnu"
export PYTHONPATH="$here:${PYTHONPATH:-}"
export OPENBLAS_NUM_THREADS=4 OMP_NUM_THREADS=4
export PGHOST="$run/socket" PGDATABASE=postgres TMPDIR="$run"
bin="$runtime/usr/lib/postgresql/18/bin"
"$bin/postgres" --version > "$run/runtime.txt"
(cd "$inputs" && sha256sum -c ARTIFACTS.SHA256)
mkdir -m 700 "$PGHOST"
"$bin/initdb" -D "$run/db" -L "$runtime/usr/share/postgresql/18" \
  --no-locale --encoding=UTF8 --auth-local=trust --auth-host=reject >/dev/null
trap '"$bin/pg_ctl" -D "$run/db" -m fast -w stop' EXIT
"$bin/pg_ctl" -D "$run/db" -l "$run/server.log" \
  -o "-h '' -k $PGHOST -c shared_buffers=2GB -c autovacuum=off" -w start
"$python" -m native.dli.experiments.run_native300k "$inputs" "$exact" "$warmup" "$run/output" "$@" \
  2>&1 | tee "$run/workload.log"
(cd "$run/output" && sha256sum COMPLETE *.jsonl > ARTIFACTS.SHA256)
validation_options=()
for option in "$@"; do
  if [[ $option == --retrain ]]; then validation_options+=(--retrain); fi
done
"$python" -m native.dli.experiments.validate_native300k "$run/output" "$exact" "${validation_options[@]}"
