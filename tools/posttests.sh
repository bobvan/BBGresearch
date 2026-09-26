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
for spec in "519.0e6:20.7" "519.0e6:40.2" "700.0e6:20.7"; do
  T=${spec%%:*}; G=${spec##*:}; D=$B/t${T}_g${G}; rm -rf $D
  python3 rawblocks.py --serial BBG0 --tune $T --rate 2.4e6 --nsamp 2097152 --gain $G --period 8 --blocks 2 --out $D --note "$NOTE" > $D.log 2>&1
  echo "=== tune $T gain $G: $(grep -c '"kind": "blk"' $D/blocks.jsonl) blocks, notclean=$(grep -c '"clean": false' $D/blocks.jsonl), adc_peak=$(grep -o '"adc_peak": [0-9.]*' $D/blocks.jsonl | head -1 | cut -d' ' -f2) ==="
  python3 - "$T" $D/blk_00001.npy <<'PY'
import sys; sys.path.insert(0,"/home/bob/tools"); import gridfold as G
G.fold(sys.argv[2], fc=float(sys.argv[1]))
PY
done
echo "PRE-REGISTERED: E -> grid ABS flat across 20.7/40.2 while pilot rises ~19 dB; at 700 MHz pilot gone, grid at apparent 26,050."
echo "                A -> grid rises with pilot; at 700 MHz grid at 18,050.   D -> grid rises with pilot (it is post-LO but pre-ADC? no: D is LO-referenced, tuner-path) ; at 700 MHz 26,050."
