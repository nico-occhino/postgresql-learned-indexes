#!/usr/bin/env bash
# Launched only by the admitted, checksum-verified PBS wrapper.
set -euo pipefail
umask 077

source_root=$1
inputs=$2
results=$3
runtime=$4
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
postgres="$runtime/postgres"
python="$runtime/venv/bin/python"
export LD_LIBRARY_PATH="$postgres/extra-libs:$postgres/usr/lib/x86_64-linux-gnu"
bin="$postgres/usr/lib/postgresql/18/bin"
share="$postgres/usr/share/postgresql/18"
vector="$postgres/usr/lib/postgresql/18/lib/vector.so"

cd "$source_root"
"$python" - "$inputs" "$vector" "$share" <<'PY'
import os
from pathlib import Path
import sys

from native.cli.experiments.replication_contract import read_json, require, sha_file

inputs, vector, share = map(Path, sys.argv[1:])
release = read_json(inputs / "release.json")
gates = inputs / "gates.json"
require(release["source_revision"] == os.environ["CLI_SOURCE_REVISION"], "release/source revision differs")
require(sha_file(vector) == release["vector_sha256"], "release shared library checksum differs")
# These exported test symbols would survive stripping. This check also
# works in the minimal job image, which has no build-tool dependency.
library = vector.read_bytes()
require(all(symbol not in library for symbol in
            (b"cli_posting_fixture\0", b"cli_fixture_generation\0")), "fixture symbols in release binary")
for name, wanted in release["extension_sha256"].items():
    require(name in ("cli.control", "cli--0.1.sql", "vector.control", "vector--0.8.7.sql", "lmi.control",
                     "lmi--0.4.sql"), "unexpected extension receipt file")
    require(sha_file(share / "extension" / name) == wanted, "extension SQL or control checksum differs")
require(len(release["extension_sha256"]) == 6, "missing required extension checksum")
require(sha_file(gates) == release["gates_sha256"], "release gate receipt checksum differs")
gate = read_json(gates)
require(gate["source_revision"] == release["source_revision"] and gate["vector_sha256"] == release["vector_sha256"],
        "gate receipt differs from this release")
require(all(gate["passed"].get(name) is True for name in ("G1", "G2", "G3_twin", "G4", "G5", "G6", "dedrift_both")),
        "release gate evidence is incomplete")
PY
"$bin/postgres" --version | grep -F 'PostgreSQL) 18.6'
cluster=$(mktemp -d "$(dirname "$results")/cluster.XXXXXXXX")
[[ ${#cluster} -lt 87 ]]
mkdir -m 700 "$cluster/socket"
"$bin/initdb" -D "$cluster/data" -L "$share" --no-locale --encoding=UTF8 --auth-local=trust --auth-host=reject
trap 'if [[ -f $cluster/data/postmaster.pid ]]; then "$bin/pg_ctl" -D "$cluster/data" -m fast -w stop; fi' EXIT
"$bin/pg_ctl" -D "$cluster/data" -l "$results/server.log"     -o "-h '' -k $cluster/socket -c dynamic_shared_memory_type=mmap" -w start
"$bin/createdb" -h "$cluster/socket" cli_replication
"$python" -m unittest discover -s tests -p test_cli_policy.py >"$results/g1.log" 2>&1
"$python" -m native.cli.experiments.run_primary --socket "$cluster/socket" --inputs "$inputs" --output "$results"
