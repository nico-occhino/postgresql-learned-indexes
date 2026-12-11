#!/usr/bin/env bash
# Local rehearsal of the A16-PG driver on the A15-PG fixture (tools/make_a15pg_fixture.py; W2-shaped, 3 batches).
#   bash tools/a16pg_local_rehearsal.sh RUNTIME_DIR TRAINER_PYTHON FIXTURE_ROOT ARM OUT_DIR replica|pitr
set -euo pipefail
runtime=${1:?}; py=${2:?}; fixture=${3:?}; arm=${4:?}; out=${5:?}; phase=${6:?}
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
echo "9cf5bbcbe636a136a53234ed961ca4269d1c5dba62e9982e7ff7f0808a1690cf  $runtime/lib/postgresql/vector.so" | sha256sum -c --quiet
mkdir -p "$out"
work=$(mktemp -d /tmp/a16.XXXX)
cleanup() {
    for d in data standby; do
        if test -f "$work/$d/postmaster.pid"; then "$runtime/bin/pg_ctl" -D "$work/$d" -m immediate -w stop >/dev/null || true; fi
    done
    cp "$work/server.log" "$out/primary-$arm-$phase.log" 2>/dev/null || true
    cp "$work/standby.log" "$out/standby-$arm-$phase.log" 2>/dev/null || true
    du -sh "$work/archive" > "$out/archive-size-$arm-$phase.txt" 2>/dev/null || true
    rm -rf "${work:?}"
}
trap cleanup EXIT
export LD_LIBRARY_PATH="$runtime/lib" PYTHONPATH="$repo" OMP_NUM_THREADS=4
mkdir -m 700 "$work/s" "$work/s2"
"$runtime/bin/initdb" -D "$work/data" -L "$runtime/share/postgresql" --no-locale -E UTF8 --auth-local=trust \
    --auth-host=reject >/dev/null
python3 - "$work" "$fixture" "$arm" "$runtime" > "$out/config-$arm-$phase.json" <<'PY'
import hashlib, json, sys
work, fixture, arm, runtime = sys.argv[1:5]
plan = f"{fixture}/W2/plan.json"
knob = {"e1": 2147483647, "dli_best": 2147483647, "cli": 2147483647, "ccli": 2147483647, "hnsw": 200}[arm]
print(json.dumps({"arm": arm, "seed": 0, "bin": f"{runtime}/bin", "data": f"{work}/data", "socket": f"{work}/s",
                  "port": 5432, "server_log": f"{work}/server.log", "standby_data": f"{work}/standby",
                  "standby_socket": f"{work}/s2", "standby_log": f"{work}/standby.log", "archive": f"{work}/archive",
                  "plan": plan, "plan_sha256": hashlib.sha256(open(plan, "rb").read()).hexdigest(),
                  "corpus": f"{fixture}/corpus.f16", "queries_file": "val.queries.f32", "queries": 20,
                  "knob": knob, "last_batch": 2, "pitr_batch": 1, "max_slot_wal_keep_mb": 4096}, indent=1))
PY
"$py" -m native.dli.experiments.a16pg "$phase" --config "$out/config-$arm-$phase.json" --output "$out/$arm-$phase"
