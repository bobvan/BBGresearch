#!/bin/bash
# FoB1 WWV step 2 (Survey, 2026-11-19): the noon set, then the series.  usage: run_step2.sh BRANCH   (1 or 2, from step 0)
# Run from the directory holding wwv_fob1_cap.py, on NewHat, by the holder.  Both commands only capture to /dev/shm/wwv_fob1.
set -u
B=${1:?branch 1 or 2}
S1=""; for m in 11 12 13 14 15 16; do S1="$S1 18:$m:28"; done
S2=""; for m in $(seq 19 59); do S2="$S2 18:$m:07"; done; for m in 00 01 02 03; do S2="$S2 19:$m:07"; done
python3 wwv_fob1_cap.py --serial NESDR2 --branch "$B" --fc 9990000 --secs 35 --label FoB1noon --start $S1
python3 wwv_fob1_cap.py --serial NESDR2 --branch "$B" --fc 9990000 --secs 13 --label FoB1ser  --start $S2
