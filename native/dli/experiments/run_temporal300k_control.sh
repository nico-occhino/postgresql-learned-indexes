#!/usr/bin/env bash
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
runtime=$(realpath "$1")
inputs=$(realpath "$2")
exact=$(realpath "$3")
out=$(realpath -m "$4")
python=$5
method=$6
model=""
use_lmi=false
case "$method" in
    lmi) use_lmi=true; model=$(realpath "$7") ;;
    ivfflat|hnsw) ;;
    *) exit 2 ;;
esac
mkdir "$out"
cd "$out"
export LD_LIBRARY_PATH="$runtime/usr/lib/x86_64-linux-gnu"
bin="$runtime/usr/lib/postgresql/18/bin"
share="$runtime/usr/share/postgresql/18"
"$bin/postgres" --version | tee runtime.txt
mkdir -m 700 socket
ln -s -- "$inputs/corpus.copy" "$inputs/queries.copy" .
(cd "$inputs" && sha256sum -c ARTIFACTS.SHA256)
OPENBLAS_NUM_THREADS=2 "$python" - "$here" "$inputs" "$model" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0,sys.argv[1])
from prepare_temporal300k import write_copy, digest, DIMENSIONS, SOURCE_SHA256
import numpy as np
query = Path(sys.argv[2]) / "queries.f32"
if digest(query) != SOURCE_SHA256[query.name]:
    raise ValueError("incorrect control query source pin")
q = np.memmap(query,mode="r",dtype="<f4",shape=(10000,DIMENSIONS))
write_copy(Path("warmup.copy"),[q[1040:1045]],DIMENSIONS,"halfvec")
if sys.argv[3]:
    model = Path(sys.argv[3])
    if digest(model) != "f6bb94054ca77bb5c460a355bcbcbfb2a0f3c52bcaba6ee754a057db08379d38":
        raise ValueError("incorrect frozen router source pin")
    Path("model.csv").write_text("qdrant-v3-300k,\\x"+model.read_bytes().hex()+"\n")
PY
"$bin/initdb" -D db -L "$share" --no-locale --encoding=UTF8 --auth-local=trust --auth-host=reject >/dev/null
trap 'if [[ -f db/postmaster.pid ]]; then "$bin/pg_ctl" -D db -m fast -w stop; fi' EXIT
"$bin/pg_ctl" -D db -l server.log -o "-h '' -k $out/socket -c shared_buffers=2GB -c autovacuum=off" -w start
"$bin/psql" -X -h "$out/socket" -d postgres -v ON_ERROR_STOP=1 -v method="$method" -v use_lmi="$use_lmi" \
  -f "$here/temporal300k_controls.sql" 2>&1 | tee control.log
OPENBLAS_NUM_THREADS=2 "$python" "$here/validate_temporal300k_control.py" "$method" "$exact" "$out"
sha256sum control_{plans,results,events}.jsonl control_validation.json control.log runtime.txt warmup.copy > ARTIFACTS.SHA256
sha256sum -c ARTIFACTS.SHA256
