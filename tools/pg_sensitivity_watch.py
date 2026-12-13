"""One-shot local watch for the authorized 13 December sensitivity analysis."""
import datetime
import os
from pathlib import Path
import re
import subprocess
import time

CHECK = r"""
set -eu
ROOT=/storage/budejovice1/home/nico/lmi-metacentrum
BR=/storage/brno2/home/nico/lmi-metacentrum
cd "$ROOT/a10-20261202"
ledger=fpg-sens-vacuum-submissions.tsv
test "$(cut -f1 "$ledger" | sort -u | wc -l)" = 33
test "$(wc -l < "$ledger")" = 33
ready=yes
while read -r job rest; do
    set -- fpg-sens-vacuum-W2-*-"$job"
    test "$#" = 1 && test -d "$1" || exit 3
    if test -e "$1/run/FAILED.json"; then echo "FAILED $job"; exit 4; fi
    if ! test -s "$1/run/driver_complete.json" || ! test -s "$1/SHA256SUMS"; then ready=no; fi
done < "$ledger"
if test "$ready" = no; then
    qstat -xf 26494953 | grep -Eq 'job_state = (Q|R|E)$' || exit 5
    echo WAIT
    exit 0
fi
statuses=$(qstat -xf $(cut -f1 "$ledger"))
test "$(echo "$statuses" | grep -c 'job_state = F$')" = 33
test "$(echo "$statuses" | grep -c 'Exit_status = 0$')" = 33
cd "$BR/pg-analysis-stage-08042c3"
echo '5f90ee6deebde157f90f871ec757ed17f2ca9e5d6deb42cc9f0b951c1b69600f  inputs.sha256' | sha256sum --quiet -c -
sha256sum --quiet -c inputs.sha256
mkdir "$BR/pg-analysis-08042c3-submission"
qsub -l select=1:ncpus=8:mem=96gb:scratch_ssd=10gb:cpu_vendor=amd:cl_zenon=False:cl_halmir=False:cl_turin=False -v "ROOT=$ROOT,IN=$PWD,STUDY=fpg-sens,OUT_ROOT=$BR" -o "$BR/pg-08042c3.out" -e "$BR/pg-08042c3.err" pg_secondary_analysis.pbs > "$BR/pg-analysis-08042c3-submission/receipt"
cat "$BR/pg-analysis-08042c3-submission/receipt"
"""


def main():
    manifest = Path('docs/research/task43/TASK43_FEASIBILITY_MANIFEST.md')
    while time.time() < 1797223500:
        now = datetime.datetime.now(datetime.timezone.utc)
        result = subprocess.check_output(['ssh', '-o', 'BatchMode=yes', '-S',
            os.path.expanduser('~/.ssh/metacentrum-control'), 'metacentrum', CHECK],
            text=True, timeout=300).strip()
        print(now, result, flush=True)
        if result == 'WAIT':
            time.sleep(300)
            continue
        if not re.fullmatch(r'[0-9]+[.]pbs-m1[.]metacentrum[.]cz', result):
            raise RuntimeError(result)
        stamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
        with manifest.open('a') as f:
            f.write(f'\n### {stamp} — F-PG matched sensitivity analysis\n\n'
                    f'Authorized analysis job {result} submitted after all 33 clean exits and markers. '
                    'Stage 08042c3 on brno2, one AMD node excluding zenon, 8 CPUs, 96 GB, '
                    '10 GB SSD, 12 h. Outputs on brno2. No retry or release.\n')
        return
    raise TimeoutError('watch expired')


if __name__ == '__main__':
    main()
