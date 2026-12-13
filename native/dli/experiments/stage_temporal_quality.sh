#!/usr/bin/env bash
# Stage the preregistered 10M temporal DLI quality job on MetaCentrum. Does not submit.
#
# Run locally from the repository root at a clean, pushed commit:
#   bash native/dli/experiments/stage_temporal_quality.sh QUALITY_INPUT_DIR SSH_CONTROL_SOCKET
#
# The native binary, SIF, PostgreSQL runtime, Python and wheels are copied from the
# validated stage of job 25840511 and must match that stage's DEPLOYMENT.SHA256, so the
# ingestion path is byte-identical. New: source.tar.gz (this commit), quality.tar.gz
# (hash-pinned cohort inputs), run_temporal_level4.pbs and revision.txt.
set -euo pipefail
umask 077
quality=$(realpath "$1")
socket=$2
host=${METACENTRUM_HOST:?user@perian.metacentrum.cz}
root=${ROOT:?research storage root}/postgresql-native-temporal-dli-20261121
previous=$root/stage-temporal-full10m-1865196.O8SPjBDx
ssh_=(ssh -F /dev/null -S "$socket" -o BatchMode=yes "$host")

[[ -z "$(git status --porcelain)" ]] || { echo "working tree is not clean" >&2; exit 1; }
revision=$(git rev-parse HEAD)
git fetch -q origin
git merge-base --is-ancestor "$revision" "origin/$(git branch --show-current)" ||
    { echo "commit $revision is not pushed" >&2; exit 1; }
python3 - "$quality" <<'EOF'
import hashlib, json, sys
from pathlib import Path
d = Path(sys.argv[1]); m = json.loads((d / "quality_manifest.json").read_text())
assert not m["smoke"], "refusing to stage smoke inputs"
for name, want in m["sha256"].items():
    assert hashlib.sha256((d / name).read_bytes()).hexdigest() == want, name
print("quality inputs verified:", len(m["sha256"]), "files")
EOF

local_tmp=$(mktemp -d)
trap 'rm -rf "$local_tmp"' EXIT
git archive --format=tar.gz -o "$local_tmp/source.tar.gz" "$revision"
tar -C "$quality" -czf "$local_tmp/quality.tar.gz" .
cp native/dli/experiments/run_temporal_level4.pbs "$local_tmp/"
printf '%s\n' "$revision" > "$local_tmp/revision.txt"

stage=$("${ssh_[@]}" "mktemp -d $root/stage-temporal-quality-${revision:0:12}.XXXXXXXX")
echo "stage: $stage"
scp -F /dev/null -o ControlPath="$socket" -q "$local_tmp"/{source.tar.gz,quality.tar.gz,run_temporal_level4.pbs,revision.txt} "$host:$stage/"
"${ssh_[@]}" bash -s -- "$previous" "$stage" <<'EOF'
set -euo pipefail
previous=$1 stage=$2
reused=(ubuntu-26.04.sif postgres18-pgvector087.tar.gz python.tar.gz wheels.tar.gz vector.so queries.copy)
for f in "${reused[@]}"; do
    cp -- "$previous/$f" "$stage/"
done
# The reused files must be byte-identical to the validated deployment.
(cd "$previous" && grep -E " ($(IFS='|'; echo "${reused[*]}" | sed 's/\./\\./g'))$" DEPLOYMENT.SHA256) > "$stage/REUSED.SHA256"
[[ $(wc -l < "$stage/REUSED.SHA256") == "${#reused[@]}" ]] || { echo "previous manifest lacks a reused file" >&2; exit 1; }
(cd "$stage" && sha256sum -c REUSED.SHA256)
(cd "$stage" && sha256sum revision.txt ubuntu-26.04.sif postgres18-pgvector087.tar.gz python.tar.gz \
    wheels.tar.gz source.tar.gz vector.so queries.copy run_temporal_level4.pbs quality.tar.gz > DEPLOYMENT.SHA256)
bash -n "$stage/run_temporal_level4.pbs"
chmod -R a-w "$stage"
sha256sum "$stage/DEPLOYMENT.SHA256"
EOF
cat <<EOF

Staged, not submitted. After review and approval, submit from $root:
  cd $root && qsub -N pg-dli-10m-quality -q q_1d \\
    -l select=1:ncpus=8:mem=192gb:scratch_ssd=400gb:cl_zenon=False:cl_halmir=False:cl_turin=False -l walltime=24:00:00 \\
    -v "DLI_LEVEL4_STAGE=$stage,DLI_CANONICAL_CORPUS=$ROOT/results/sisap23-matched-final-20261028-01/corpus.f16le,DLI_TEMPORAL_ROWS=10120191,DLI_LEVEL4_ALLOCATOR=recycle,DLI_TEMPORAL_QUALITY=1,DLI_RESOURCE_GATE_DIR=$root/runs/25828252.pbs-m1.metacentrum.cz,DLI_RESOURCE_GATE_JOB=25828252.pbs-m1.metacentrum.cz" \\
    $stage/run_temporal_level4.pbs
EOF
