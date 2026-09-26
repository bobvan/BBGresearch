#!/bin/bash
# Three-tune discriminant for the comb-grid displacement (pre-registered 2026-09-26 by Survey).
# H_fixed: displacement identical at all tunes. H_image: shifts by 2*dfc mod 32 kHz.
# Run ONLY after run1 has ended (one dongle). Two blocks per tune, ~1 min total. Leaves state as found.
set -u
cd /home/bob/tools
B=~/survey_ch22_comb/threetune; mkdir -p $B
NOTE="same chain as run1; three-tune discriminant for the comb-grid displacement; NESDR1 present, parked tuner branch, untouched"
for T in 519.008e6 518.992e6 519.004e6; do
  D=$B/tune_$T; rm -rf $D
  python3 rawblocks.py --serial BBG0 --tune $T --rate 2.4e6 --nsamp 2097152 --gain 20.7 --period 8 --blocks 2 --out $D --note "$NOTE" > $D.log 2>&1
  echo "tune $T: $(grep -c '"kind": "blk"' $D/blocks.jsonl) blocks, notclean=$(grep -c '"clean": false' $D/blocks.jsonl)"
done
echo "=== analysis (fc passed per tune) ==="
for T in 519.008e6 518.992e6 519.004e6; do
  echo "--- tune $T ---"
  python3 - "$T" $B/tune_$T/blk_*.npy <<'PY'
import sys; sys.path.insert(0,"/home/bob/tools"); import ch22_anchor as A, numpy as np
fc=float(sys.argv[1]); res=[A.analyse(p, fc=fc, verbose=False) for p in sys.argv[2:]]
res=[r for r in res if r]
for r in res:
    print("  df_LO(lines)=%+9.1f Hz  grid_disp=%+9.1f Hz  (mod32k %+8.1f)  pilot_app_off=%+8.2f Hz  r-1=%+.4f ppm  even-odd=%+.2f dB  lines=%d"%(
      r["df_LO_hz"], r.get("grid_displacement_hz",float("nan")), r.get("grid_displacement_hz",0)%32000, r.get("pilot_app_off_hz",float("nan")), r["r_ppm"], r["lvl_even_db"]-r["lvl_odd_db"], r["validated"]))
PY
done
echo "PRE-REGISTERED (displacement mod 32k, apparent; run1 baseline +18050):"
echo "  A  true RF displacement      0 x df :  +18050 @ +8k   +18050 @ -8k   +18050 @ +4k"
echo "  D  LO-referenced replica     1 x df :  +26050 @ +8k   +10050 @ -8k   +22050 @ +4k"
echo "  I  tuner image (excluded by fold) 2 x df :   +2050 @ +8k    +2050 @ -8k   +26050 @ +4k"
echo "  E  ADC-direct replica (DDC-referenced) 0 x df : +18050 at all three -- SAME AS A. Retune cannot split A/E;"
echo "     the drift test (E: +1, A: 0) and the gain step (E: grid flat, A: grid rises) do."
echo "  (+8 kHz alone separates A/E from D from I by >= 8 kHz; -8 kHz splits D from I; +4 kHz confirms)"
