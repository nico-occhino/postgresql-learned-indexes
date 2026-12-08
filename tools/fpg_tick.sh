#!/bin/bash
# Overnight F-PG monitor tick: job states per submission list, walltime recoveries (fpg_recover.py), failures.
# Read-only except for fpg_recover.py on windows killed at walltime.   bash fpg_tick.sh A10_DIR
A=${1:?a10 directory}
date -u
for f in "$A"/fpg-primary-*-submissions.tsv; do
  n=$(basename "$f" -submissions.tsv | sed s/fpg-primary-//)
  echo "$n: $(cut -f1 "$f" | while read -r j; do qstat -x -f "$j" | grep -E "job_state|Exit_status" | awk '{print $3}' | tr '\n' ' '; echo; done | sort | uniq -c | sed 's/^ *//' | tr '\n' ';')"
done
for f in "$A"/fpg-primary-*-submissions.tsv; do
  while IFS=$'\t' read -r j wl arm set first last q; do
    info=$(qstat -x -f "$j")
    e=$(echo "$info" | grep Exit_status | awk '{print $3}')
    [ -n "$e" ] || continue
    [ "$e" = 0 ] && continue
    grep -qx "${j%%.*}" "$A/fpg-primary-plan/handled-failures.txt" 2>/dev/null && continue  # already resumed/rerun
    qs=""; [ "$q" != "-" ] && qs="-q$q"
    d=$(ls -d "$A/fpg-primary-$wl-$arm-$set-b$first-$last$qs-$j" 2>/dev/null)
    case "$e" in
      -29|271)
        if [ -n "$d" ] && [ ! -f "$d/RECOVERY.json" ]; then
          echo "RECOVER $j: $(python3 -I "$A/fpg-primary-plan/fpg_recover.py" "$d" "$j")"
        fi ;;
      *)
        wt=$(echo "$info" | grep resources_used.walltime | awk '{print $3}')
        host=$(echo "$info" | grep "exec_host =" | awk '{print $3}')
        echo "FAIL $(basename "$f" -submissions.tsv) $j $wl $arm $set b$first-$last q$q exit=$e wt=$wt host=$host dir=$([ -n "$d" ] && echo y || echo n) err=$(head -c 120 "$d/run/FAILED.json" 2>/dev/null)" ;;
    esac
  done < "$f"
done
for j in 26407830 26395824 26408827; do echo "$j $(qstat -x -f $j | grep -E "job_state|Exit_status" | awk '{print $3}' | tr '\n' ' ')"; done
