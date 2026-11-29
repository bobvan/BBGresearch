#!/bin/bash
# redsea on every slot of both sites (registration f96ca3b6 + AMENDMENT-1; redsea 7370636e as in the 11-25 check)
S=/tmp/claude-1000/-home-bob-git-BBGresearch-survey/b05c6db1-cf95-4f7f-ae87-e5a3ea208064/scratchpad/twosite; mkdir -p "$S" red0 red1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
one() { # site capture station tag
  local t="$S/$4.s16"
  nice -19 python3 mpx_any.py "$2" "$3" "$t" > /dev/null 2>"red$1/$4.err" && nice -19 ~/third_party/redsea/build/redsea -r 240000 --time-from-start --show-raw < "$t" > "red$1/$4.jsonl" 2>>"red$1/$4.err"; cp "$t.json" "red$1/$4.meta.json" 2>/dev/null; rm -f -- "${t:?}" "${t:?}.json"
}
for u in /exp/survey/rds_2site_fob0/slot*.u8; do b=$(basename $u .u8); st=$(echo $b | cut -d_ -f2); [ -s red0/$b.jsonl ] && continue; while [ $(jobs -r | wc -l) -ge 3 ]; do sleep 2; done; one 0 $u $st $b & done
for d in /exp/survey/rds_fob1/slot*; do b=$(basename $d); st=${b#*_}; u=$(ls $d/*.u8 2>/dev/null | head -1); [ -z "$u" ] && continue; [ -s red1/$b.jsonl ] && continue; while [ $(jobs -r | wc -l) -ge 3 ]; do sleep 2; done; one 1 $u $st $b & done
wait; echo SCOREDONE $(date -u +%FT%TZ)
