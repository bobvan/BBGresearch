#!/bin/bash
# The 7 dB pad arm, matching the 13 dB arm measurement for measurement.
#
# Every stage declares --config pad7.  The scripts cannot verify what is
# physically in the chain, and a wrong label is indistinguishable from a wrong
# result -- so DO NOT run this until the 7 dB pad is actually fitted.
#
# Stage 0 is a gate, not a measurement: if the comb has not moved by roughly the
# +6 dB the pad change implies, the chain is not what the label says and every
# later stage would be mislabelled.  It runs first and its output is meant to be
# read before trusting anything after it.
set -u
cd "$(dirname "$0")"
LOG=~/pad7-run.log
exec > >(tee -a "$LOG") 2>&1
echo "=== pad7 arm started $(date -Is) ==="

echo; echo "--- stage 0: chain gate (expect ~+6 dB vs pad13 at 10 MHz) ---"
python3 rspclock.py --config pad7 --freqs 10e6 --ifgr 59 --blocks 3 \
        --out ~/pad7-gate.jsonl 2>&1 | grep -vE '^(ALSA|RtApi|Found Rafael|\[INFO\]|Runtime|  ret|  arrmean)'

echo; echo "--- stage 1: RSPduo gain transfer / P1dB, 4 centres ---"
python3 rspclock.py --config pad7 --freqs 10e6,80e6,190e6,521e6 \
        --ifgr 59,56,53,50,47,44,41,38,35,32,29,26 --blocks 2 \
        --out ~/rspgain-pad7.jsonl 2>&1 | grep -vE '^(ALSA|RtApi|Found Rafael|\[INFO\]|Runtime|  ret|  arrmean)'

echo; echo "--- stage 2: RTL-SDR band scan, same chain (the 25-75 MHz control) ---"
python3 rtlbands.py --config pad7 --f-lo 25e6 --f-hi 260e6 --points 48 \
        --out ~/rtlbands-pad7.jsonl 2>&1 | grep -vE '^(ALSA|RtApi|Found Rafael|\[INFO\]|Runtime|  ret|  arrmean|PLL not locked|Allocating|direct sampling)'

echo; echo "--- stage 3: RSPduo band scan 5-1000 MHz, edge at 419.92 re-checked ---"
python3 rspbands.py --config pad7 --f-lo 5e6 --f-hi 1000e6 --points 200 \
        --out ~/rspbands-pad7.jsonl 2>&1 | grep -vE '^(ALSA|RtApi|Found Rafael|\[INFO\]|Runtime|  ret|  arrmean)'

echo; echo "--- stage 4: RSPduo clock ratio and LO offset ---"
python3 rspclock.py --config pad7 --freqs 10e6,80e6,190e6,521e6 --blocks 5 \
        --out ~/rspclock-pad7.jsonl 2>&1 | grep -vE '^(ALSA|RtApi|Found Rafael|\[INFO\]|Runtime|  ret|  arrmean)'

echo; echo "=== pad7 arm finished $(date -Is) ==="
