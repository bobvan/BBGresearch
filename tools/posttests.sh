#!/bin/bash
# Post-run tests for hypothesis E (ADC-direct replica), pre-registered 2026-09-26. One dongle; run after run1.
#  GAIN STEP  519.0 MHz at 20.7 dB then 40.2 dB tuner gain: pilot rises ~dB-for-dB; an ADC-direct replica
#             (never passes the tuner) stays FLAT. A / D predict the grid rises with the pilot.
#  DEAD BAND  park at 700.0 MHz (tracking filter kills real UHF signals; pilot must vanish): E predicts the
#             grid PERSISTS at baseband phase ~ -5,950 Hz -> apparent phase 26,050 (700e6 mod 32k = 0, +181 MHz
#             retune = +8,000 mod 32k); A predicts a true-RF comb line set at 18,050; D also 26,050 (LO-referenced).
set -u; cd /home/bob/tools
B=~/survey_ch22_comb/posttests; mkdir -p $B
NOTE="same chain as run1; E-discriminants; NESDR1 present, parked tuner branch, untouched"
# RATE STEP (lead, from librtlsdr 2.0.2 source): the R820T IF the DDC removes is a function of the REQUESTED
# SAMPLE RATE (int_freq = 1,815,000 @2.4M; 1,625,000 @2.048M; 1,700,000 @1.024M; 3,570,000 @3.2M).
# E (ADC-direct replica) predicts the grid's apparent phase steps 18,050->17,000->28,000->10,000 with rate;
# A and F predict it does NOT move. Same tune, same gain: only the rate changes.
for spec in "519.0e6:20.7:2.048e6" "519.0e6:20.7:1.024e6"; do
  T=${spec%%:*}; rest=${spec#*:}; G=${rest%%:*}; R=${rest##*:}; D=$B/t${T}_g${G}_r${R}; rm -rf $D
  python3 rawblocks.py --serial BBG0 --tune $T --rate $R --nsamp 2097152 --gain $G --period 8 --blocks 2 --out $D --note "$NOTE; RATE STEP" > $D.log 2>&1
  echo "=== tune $T gain $G RATE $R: $(grep -c '"kind": "blk"' $D/blocks.jsonl) blocks, notclean=$(grep -c '"clean": false' $D/blocks.jsonl) ==="
  python3 - "$T" "$R" $D/blk_00001.npy <<'PY'
import sys; sys.path.insert(0,"/home/bob/tools"); import gridfold as G
G.fold(sys.argv[3], fc=float(sys.argv[1]), rate=float(sys.argv[2]))
PY
done
echo "RATE-STEP PRE-REGISTERED: E -> 17,000 @2.048M, 28,000 @1.024M ;  A/F -> 18,050 at both."
for spec in "519.0e6:20.7" "519.0e6:40.2" "700.0e6:20.7" "190.0e6:20.7"; do
  T=${spec%%:*}; G=${spec##*:}; D=$B/t${T}_g${G}; rm -rf $D
  python3 rawblocks.py --serial BBG0 --tune $T --rate 2.4e6 --nsamp 2097152 --gain $G --period 8 --blocks 2 --out $D --note "$NOTE" > $D.log 2>&1
  echo "=== tune $T gain $G: $(grep -c '"kind": "blk"' $D/blocks.jsonl) blocks, notclean=$(grep -c '"clean": false' $D/blocks.jsonl), adc_peak=$(grep -o '"adc_peak": [0-9.]*' $D/blocks.jsonl | head -1 | cut -d' ' -f2) ==="
  python3 - "$T" $D/blk_00001.npy <<'PY'
import sys; sys.path.insert(0,"/home/bob/tools"); import gridfold as G
G.fold(sys.argv[2], fc=float(sys.argv[1]))
PY
done
echo "F (sawtooth PM sideband, A_pp=16 ns, f_m~2256 Hz): dominant order m=round(n*32000*16e-9): 519 MHz m=8 -> 18,048;"
echo "   700 MHz n=21875 M=11.2 -> m=11 -> 24,816 (apparent ~24,780);  190 MHz n=5938 M=3.04 -> m=3 -> 6,768 (apparent ~22,730)."
echo "   A: 18,050 at every tune.  D/E: 26,050 @700, 10,050 @190.  F is the only one that MOVES WITH n."
echo "PRE-REGISTERED: E -> grid ABS flat across 20.7/40.2 while pilot rises ~19 dB; at 700 MHz pilot gone, grid at apparent 26,050."
echo "                A -> grid rises with pilot; at 700 MHz grid at 18,050.   D -> grid rises with pilot (it is post-LO but pre-ADC? no: D is LO-referenced, tuner-path) ; at 700 MHz 26,050."
