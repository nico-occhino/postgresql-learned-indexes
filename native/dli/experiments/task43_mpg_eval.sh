#!/bin/bash
# M-PG evaluation (inside the pinned container; started by task43_mpg_eval.pbs). Restores one build's stopped
# snapshot to node-local scratch, evicts it from the page cache, starts the server with the snapshot's own settings
# (the registered memory settings travel in its postgresql.conf) and runs run_memory_eval.py.
set -eo pipefail
: "${ARM:?}" "${KNOB:?}" "${MPG_REQUESTED_BYTES:?}" "${MPG_MEMORY_CGROUP:?}"
w=/job/mpg
mkdir "$w"
tar -xzf /inputs/runtime.tar.gz -C "$w"
(cd "$w" && sha256sum -c --quiet /inputs/binaries.sha256)
export LD_LIBRARY_PATH="$w/runtime/lib"
bin="$w/runtime/bin"
mkdir "$w/source" && tar -xf /inputs/source.tar -C "$w/source"
tar -xzf /inputs/trainer.tar.gz -C "$w"
"$w/python/bin/python3.12" -m venv "$w/venv"
"$w/venv/bin/python" -m pip install --disable-pip-version-check --no-index --no-deps "$w/wheels/"*.whl \
  > /outputs/python-install.log 2>&1
py="$w/venv/bin/python"
# Fail before snapshot restore/server startup if the bind or cap is wrong.
"$py" "$w/source/native/dli/experiments/task43_mpg_cgroup.py" \
  --requested-bytes "$MPG_REQUESTED_BYTES" --directory "$MPG_MEMORY_CGROUP" \
  --host-proof /outputs/cgroup-host.json --output /outputs/cgroup-container.json
# The snapshot: exactly the archive the build hashed.
snap=$(ls /build/snapshot-*.tar)
test "$(echo "$snap" | wc -l)" = 1
expected=$(cut -d' ' -f1 /build/nodes/*.snapshot.sha256)
test "$(sha256sum "$snap" | cut -d' ' -f1)" = "$expected"
tar -xf "$snap" -C "$w"
echo "$expected" > /outputs/snapshot.sha256
# Cold start: drop the snapshot (and the archive just read) from the page cache.
"$py" -I -c '
import os, sys
for root in sys.argv[1:]:
    paths = [root] if os.path.isfile(root) else [os.path.join(d, f) for d, _, fs in os.walk(root) for f in fs]
    for path in paths:
        fd = os.open(path, os.O_RDONLY)
        try:
            os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
        finally:
            os.close(fd)
' "$w/data" "$snap"
mkdir -m 700 "$w/sock"
"$bin/pg_ctl" -D "$w/data" -l "$w/server.log" -w -t 300 \
  -o "-c listen_addresses='' -c unix_socket_directories=$w/sock -c autovacuum=off" start
rc=0
export PGHOST="$w/sock" OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
cd "$w/source"
"$py" -m native.dli.experiments.run_memory_eval --build "/build/$ARM" --config "/build/config-$ARM.json" \
  --cgroup-directory "$MPG_MEMORY_CGROUP" --cgroup-proof /outputs/cgroup-host.json \
  --expect-limit "$MPG_REQUESTED_BYTES" --knob "$KNOB" --data-dir "$w/data" --output /outputs/eval \
  > /outputs/eval.log 2>&1 || rc=$?
bash /inputs/task43_stop_postgres.sh "$bin/pg_ctl" "$w/data" /outputs/stop.log || rc=1
cp "$w/server.log" /outputs/server.log
exit "$rc"
