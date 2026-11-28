#!/usr/bin/env bash
# Package reviewed source and supplied inputs. This script never submits a job.
set -euo pipefail
umask 077

if (( $# != 5 )); then
    echo 'usage: stage_replication.sh COMMIT REMOTE BRANCH INPUTS NEW_STAGE' >&2
    exit 2
fi
commit=$1
remote=$2
branch=$3
inputs=$4
stage=$5
[[ $commit =~ ^[a-f0-9]{40}$ && $remote =~ ^[A-Za-z0-9_.][A-Za-z0-9_.-]*$ ]]
git check-ref-format "refs/heads/$branch"
git remote get-url "$remote" >/dev/null
advertisement=$(git ls-remote --exit-code --refs "$remote" "refs/heads/$branch")
[[ $advertisement == "$commit"$'\t'"refs/heads/$branch" ]] || {
    echo 'stage commit must equal the current advertised branch head' >&2
    exit 1
}
git cat-file -e "$commit^{commit}"
[[ -d $inputs ]]
if [[ -n $(find "$inputs" ! -type f ! -type d -print -quit) ]]; then
    echo 'release inputs must be plain files and directories' >&2
    exit 1
fi
# Resolve paths before creating the stage. A stage inside its own input
# directory would recursively copy itself.
input_root=$(realpath "$inputs")
stage_root=$(realpath -m "$stage")
[[ $stage_root != "$input_root" && $stage_root != "$input_root/"* ]]
mkdir -- "$stage_root"
git archive --format=tar "$commit" >"$stage_root/source.tar"
git show "$commit:native/cli/experiments/run_replication.pbs" >"$stage_root/run_replication.pbs"
printf '%s\n' "$commit" >"$stage_root/revision.txt"
cp -R -- "$input_root" "$stage_root/inputs"
(
    cd "$stage_root"
    find inputs -type f -print0 | LC_ALL=C sort -z | xargs -0r sha256sum >inputs.sha256
    [[ -s inputs.sha256 ]]
    sha256sum -c --strict inputs.sha256
    sha256sum source.tar run_replication.pbs revision.txt inputs.sha256 >STAGE.sha256
    sha256sum -c --strict STAGE.sha256
)
chmod -R a-w "$stage_root"
