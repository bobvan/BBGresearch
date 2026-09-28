#!/bin/bash
# Post-run analysis for the ch22-pilot-vs-comb run. Run ONLY after the capture and the post-tests have
# finished (dongle free, CPU free). Idempotent; kills by PID found with the bracket idiom, never pkill -f.
set -u; cd /home/bob/tools
R=~/survey_ch22_comb
echo "=== $(date -u +%H:%M:%SZ) postrun start ==="
# 1. stop any analysis still writing the v1 or v3 files (the waiter's trailing v1 pass; the pre-run v3 pass)
for pat in "[c]h22_anchor.py --jsonl $R/run1_anchor.jsonl" "[c]h22_anchor.py --jsonl $R/run1_anchor_v3.jsonl"; do
  for p in $(ps -eo pid,args | grep -E "$pat" | awk '{print $1}'); do echo "stopping analysis pid $p"; kill $p; done
done; sleep 2
# 2. servo journal over the WHOLE run window (+ post-tests), applied sign handled downstream
journalctl -u ts2phc --since "2026-09-26 17:05:00 UTC" --no-pager -o short-unix 2>/dev/null \
  | grep -oE "^[0-9]+\.[0-9]+.*freq +-?[0-9]+" | awk '{print $1, $NF}' > $R/ts2phc_freq.txt
echo "servo series: $(wc -l < $R/ts2phc_freq.txt) lines"
# 3. sharded final pass into v3 (skips blocks already done), 3 workers on the freed cores
bash ch22_parallel.sh $R/run1_anchor_v3.jsonl 3 $(ls $R/run1/blk_*.npy)
echo "v3 now $(wc -l < $R/run1_anchor_v3.jsonl) blocks of $(ls $R/run1/blk_*.npy | wc -l)"
# 4. final tables, both windows
echo; echo "=================== FINAL: all blocks ==================="; python3 ch22_final.py $R/run1_anchor_v3.jsonl $R/ts2phc_freq.txt
echo; echo "=================== FINAL: first hour skipped ==================="; python3 ch22_final.py $R/run1_anchor_v3.jsonl $R/ts2phc_freq.txt --skip-first-hour
echo; echo "=================== drift test (v3) ==================="; python3 comb_pilot_codrift.py $R/run1_anchor_v3.jsonl $R/ts2phc_freq.txt
echo; echo "=== $(date -u +%H:%M:%SZ) postrun done; locks: ==="; python3 radiolock.py --status | grep -E "comb|BBG0"; cat /sys/class/ptp/ptp0/pins/*
