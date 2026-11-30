#!/usr/bin/env bash
# Run complete binary COPY inputs in a disposable cluster on Linux disk.
set -euo pipefail
if (( $# < 3 )); then
    echo "Usage: bash run_sisap300k.sh NATIVE_RUNTIME PREPARED_INPUT {halfvec|vector} ..." >&2
    exit 2
fi
src=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
runtime=$(realpath "$1")
input=$(realpath "$2")
# A prepared input root gets one set of measured outputs. Preserve previous
# evidence, including partial traces from failed trials.
for type in "${@:3}"; do
    case "$type" in halfvec|vector) ;; *) echo 'invalid precision' >&2; exit 2 ;; esac
    if [[ -e "$input/$type/run.log" ]]; then
        echo "Run evidence already exists for $type in $input; use a fresh prepared input root." >&2
        exit 2
    fi
done
work=$(mktemp -d -p /var/tmp lmi-sisap300k-db.XXXXXXXX)
echo "Database scratch: $work"
export LD_LIBRARY_PATH="$runtime/usr/lib/x86_64-linux-gnu"
bin="$runtime/usr/lib/postgresql/18/bin"
share="$runtime/usr/share/postgresql/18"
mkdir -m 700 "$work/socket"
"$bin/initdb" -D "$work/data" -L "$share" --no-locale --encoding=UTF8 --auth-local=trust --auth-host=reject >/dev/null
stop() { "$bin/pg_ctl" -D "$work/data" -m fast -w stop; }
trap 'if test -f "$work/data/postmaster.pid"; then stop; fi' EXIT
"$bin/pg_ctl" -D "$work/data" -l "$work/server.log" -o "-h '' -k $work/socket -c dynamic_shared_memory_type=mmap -c shared_buffers=1GB" -w start
export PGHOST="$work/socket"
psql() { "$bin/psql" -X -v ON_ERROR_STOP=1 "$@"; }
pin=$(python3 -c 'import sys,json; print(json.load(open(sys.argv[1]))["model_sha256"])' "$input/inputs.json")
for type in "${@:3}"; do
    case "$type" in
        halfvec) lmi_ops=lmi_research.lmi_halfvec_cosine_ops ;;
        vector) lmi_ops=lmi_research.lmi_cosine_ops ;;
        *) echo 'invalid precision' >&2; exit 1 ;;
    esac
    db="sisap_$type"
    cd "$input/$type"
    "$bin/createdb" "$db"
    (
      psql -d "$db" -v type="$type" -f "$src/sisap300k_setup.sql"
      build() {
        local method=$1 table=$2 name=$3 ddl=$4
        psql -d "$db" -v method="$method" -v table_name="$table" -v index_name="$name" \
             -v ddl="$ddl" -f "$src/sisap300k_build.sql"
      }
      build ivfflat ivf_corpus bench_ivf "CREATE INDEX bench_ivf ON ivf_corpus USING ivfflat (embedding ${type}_cosine_ops) WITH (lists=548);"
      build hnsw hnsw_corpus bench_hnsw "CREATE INDEX bench_hnsw ON hnsw_corpus USING hnsw (embedding ${type}_cosine_ops) WITH (m=16,ef_construction=128);"
      build lmi lmi_corpus bench_lmi "CREATE INDEX bench_lmi ON lmi_corpus USING lmi (embedding $lmi_ops) WITH (lists=548,model_name='qdrant-v3-300k',model_sha256='$pin');"
      psql -d "$db" -f "$src/sisap300k_measure.sql"
    ) 2>&1 | tee "$input/$type/run.log"
done
