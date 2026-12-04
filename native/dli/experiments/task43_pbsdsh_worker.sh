#!/bin/bash
# Run one fixed worker command from a PBS allocation. PBS task stdout is not
# reliably returned by pbsdsh, so redirect before attempting any setup. Avoid
# nounset: site-provided module scripts can legitimately inspect unset values.
set -eo pipefail
if [ "$#" -lt 3 ]; then
    printf 'usage: worker LOG_DIR EXPECTED_HOST COMMAND [ARG...]\n' >&2
    exit 64
fi
log_dir=$1
expected_host=$2
shift 2
case "$expected_host" in
    ''|*[!A-Za-z0-9.-]*) printf 'invalid expected host\n' >&2; exit 64 ;;
esac
mkdir -p -- "$log_dir"
exec >"$log_dir/$expected_host.log" 2>&1
printf 'worker starting; expected_host=%s\n' "$expected_host"
actual_host=$(hostname -s)
if [ "${expected_host%%.*}" != "$actual_host" ]; then
    printf 'worker host mismatch: observed=%s\n' "$actual_host"
    exit 65
fi
# PBS task environments can be sparse; derive this without credentials.
export LOGNAME="${LOGNAME:-$(id -un)}"
printf 'worker host verified: %s\n' "$actual_host"
if "$@"; then status=0; else status=$?; fi
printf 'worker finished with status=%s\n' "$status"
exit "$status"
