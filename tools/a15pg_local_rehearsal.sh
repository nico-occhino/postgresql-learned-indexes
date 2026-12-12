#!/usr/bin/env bash
# Local rehearsal of the A15-PG driver on the synthetic F-PG fixture (8,000 rows, 3 batches; W2 has deletes).
#   bash tools/a15pg_local_rehearsal.sh RUNTIME_DIR TRAINER_PYTHON FIXTURE_ROOT ARM OUT_DIR [KILL_POINTS]
# RUNTIME_DIR: the unpacked sealed runtime 26336463; TRAINER_PYTHON: python of the sealed trainer environment;
# FIXTURE_ROOT: output of native.dli.experiments.make_fpg_e2e_fixture. Base batch 0, trial batch 1, next batch 2.
set -euo pipefail
runtime=${1:?}; py=${2:?}; fixture=${3:?}; arm=${4:?}; out=${5:?}; points=${6:-insert,delete,vacuum,publication,checkpoint}
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
echo "9cf5bbcbe636a136a53234ed961ca4269d1c5dba62e9982e7ff7f0808a1690cf  $runtime/lib/postgresql/vector.so" | sha256sum -c --quiet
mkdir -p "$out"
work=$(mktemp -d /tmp/a15.XXXX)   # short path: Unix socket names are limited to 107 bytes
cleanup() {
    if test -f "$work/data/postmaster.pid"; then "$runtime/bin/pg_ctl" -D "$work/data" -m immediate -w stop >/dev/null || true; fi
    cp "$work/server.log" "$out/server-$arm.log" 2>/dev/null || true
    rm -rf "${work:?}"
}
trap cleanup EXIT
export LD_LIBRARY_PATH="$runtime/lib" PYTHONPATH="$repo" OMP_NUM_THREADS=4
mkdir -m 700 "$work/s"
"$runtime/bin/initdb" -D "$work/data" -L "$runtime/share/postgresql" --no-locale -E UTF8 --auth-local=trust \
    --auth-host=reject >/dev/null
index=$(python3 -c "print(('e1','dli_best','cli','ccli','hnsw').index('$arm'))")
python3 - "$work" "$fixture" "$arm" "$index" "$runtime" > "$out/config-$arm.json" <<'PY'
import hashlib, json, sys
work, fixture, arm, index, runtime = sys.argv[1:6]
plan = f"{fixture}/W2/plan.json"
print(json.dumps({"arm": arm, "seed": 20261215 + int(index), "bin": f"{runtime}/bin", "data": f"{work}/data",
                  "socket": f"{work}/s", "server_log": f"{work}/server.log", "base_copy": f"{work}/base",
                  "plan": plan, "plan_sha256": hashlib.sha256(open(plan, "rb").read()).hexdigest(),
                  "corpus": f"{fixture}/corpus.f16", "queries_file": "val.queries.f32", "queries": int(__import__("os").environ.get("A15_QUERIES", "1")),
                  "base_batch": 0, "server_options": __import__("os").environ.get("A15_SERVER_OPTIONS", "")}, indent=1))
PY
"$py" -m native.dli.experiments.a15pg prepare --config "$out/config-$arm.json" --output "$out/$arm"
"$py" -m native.dli.experiments.a15pg trials --config "$out/config-$arm.json" --output "$out/$arm" --kill-points "$points"
