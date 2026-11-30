#!/usr/bin/env bash
# Pass a clean, pinned runtime from the native regression harness and Python.
set -euo pipefail
runtime=$(realpath "$1")
python=$2
repo=$(cd "$(dirname "$0")/../../.." && pwd)
scratch=$(mktemp -d /tmp/dli-trainer.XXXXXXXX)
export LD_LIBRARY_PATH="$runtime/usr/lib/x86_64-linux-gnu"
bin="$runtime/usr/lib/postgresql/18/bin"
share="$runtime/usr/share/postgresql/18"
mkdir -m 700 "$scratch/socket"
cd "$repo"
"$python" - "$scratch" <<'PY'
import sys
from pathlib import Path
import numpy as np
rng = np.random.default_rng(82)
vectors = np.repeat(np.array([[1,0],[0,1],[-1,0],[0,-1]]), 100, axis=0)
vectors = (vectors + rng.normal(0,0.03,vectors.shape)).astype("<f2")
np.save(Path(sys.argv[1]) / "vectors.npy", vectors, allow_pickle=False)
PY
"$python" -m native.dli.train_router "$scratch/vectors.npy" "$scratch/first" --buckets 4
"$python" -m native.dli.train_router "$scratch/vectors.npy" "$scratch/second" --buckets 4
cmp "$scratch/first/router.bin" "$scratch/second/router.bin"
pin=$(sha256sum "$scratch/first/router.bin" | cut -d' ' -f1)
cd "$scratch"
"$bin/initdb" -D db -L "$share" --no-locale --encoding=UTF8 --auth-local=trust --auth-host=reject >/dev/null
trap 'if [[ -f db/postmaster.pid ]]; then "$bin/pg_ctl" -D db -m fast -w stop; fi' EXIT
"$bin/pg_ctl" -D db -l server.log -o "-h '' -k $scratch/socket" -w start
"$bin/psql" -X -h "$scratch/socket" -d postgres -v ON_ERROR_STOP=1 \
  -v model_path="$scratch/first/router.bin" -v model_sha="$pin" -f "$repo/native/dli/tests/trained_router.sql"
"$python" - <<'PY'
import hashlib, json, struct
from pathlib import Path
import numpy as np
payload = Path("first/router.bin").read_bytes()
magic, d, h, b = struct.unpack_from("<4sIII",payload)
meta = json.loads(Path("first/training.json").read_text())
assert (magic, d, h, b) == (b"LMI1",2,128,4)
assert meta["model_sha256"] == hashlib.sha256(payload).hexdigest()
assert meta["sample_count"] == 400 and meta["training_invocations"] == 1
weights = np.frombuffer(payload, "<f4", offset=16)
w1 = weights[:h*d].reshape(h,d)
b1 = weights[h*d:h*(d+1)]
w2 = weights[h*(d+1):-b].reshape(b,h)
b2 = weights[-b:]
oracle = w2 @ np.maximum(w1[:,0] + b1,0) + b2
np.testing.assert_allclose(json.loads(Path("native_logits.json").read_text()),oracle,atol=2e-6,rtol=0)
print("PASS: reproducible training bytes, native logits, pinned halfvec build and exact all-bucket results")
print("Model SHA-256:",meta["model_sha256"])
PY
