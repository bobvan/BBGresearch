#!/bin/bash
# Tonight: the deferred desense check, then the WWV demonstration the abstract needs.
#
# PHASE 1 alone, because it turns the comb OFF for its pedestal bracket and that
# would corrupt any concurrent measurement on the same chain.
# PHASE 2 runs both receivers at once on the same splitter, which is the point:
# the dongle and the X310 see identical signals, so the comparison is a receiver
# comparison and not a propagation one.
#
# WHY THE DONGLE MATTERS HERE.  The X310 is GNSS-disciplined, so its uncorrected
# error is ~3 ppb and the comb has nothing to remove -- last night measured the
# method's FLOOR, not its value.  The dongle has a real ppm-scale crystal error,
# so correcting it against caesium-referenced WWV is the abstract's actual
# demonstration.  MEASURED 2026-09-19: the comb is STRONGER on the dongle in
# direct sampling (+29.7 dB discriminant at 9.984 MHz) than on the BasicRX; what
# is marginal is the WWV carrier, 22 dB in daylight against a 25 dB gate.
#
# Dongle frequencies stop at 10 MHz: direct sampling is genuine below the
# RTL2832's 14.4 MHz Nyquist and aliased above it.
# Every tuned centre is snapped to a comb LINE by the tool -- tuning to the
# carrier puts 10 MHz exactly half a spacing off and the grid fits the midpoints.
set -u
cd "$(dirname "$0")"
LOG=~/tonight.log
exec > >(tee -a "$LOG") 2>&1
echo "=== tonight started $(date -Is) ==="

DESENSE_H=${1:-1.0}
WWV_H=${2:-7.0}

echo
echo "--- PHASE 1: 7 dB desense check, ch26 measurement / ch22 control (Survey's design) ---"
echo "    decision rule: ch26 above ~12 sigma with no lost blocks -> 7 dB safe;"
echo "                   below ~10 or dropping blocks -> too hot, revert to 13 dB"
python3 desense7.py --hours "$DESENSE_H" --nsamp 262144 --nfft 131072 \
        --period-s 25 --comb-off-blocks 3 --config pad7 \
        --out ~/desense7-pad7.jsonl 2>&1 \
  | grep -vE 'PLL not locked|Allocating|direct sampling|Found Rafael|ttached kernel'

echo
echo "--- PHASE 2: dongle on WWV, X310 BasicRX on Survey's AM census, same splitter ---"
echo "    The X310 slot goes to the AM band rather than repeating last night's"
echo "    WWV floor (-0.06 ppb, n=277, already measured).  530-1700 kHz fits in one"
echo "    capture so every carrier is measured against ONE comb, k=0 so the comb"
echo "    artefact is absent, and there is no LO -- the one configuration where an"
echo "    absolute comb-referenced carrier frequency has nothing hanging over it."
python3 -u amcensus.py --config pad7 --hours "$WWV_H" --period-s 45 \
        --out ~/amcensus.jsonl > ~/amcensus.log 2>&1 &
X310_PID=$!
sleep 5
python3 -u wwvrun.py --radio rtl --config pad7 --hours "$WWV_H" \
        --rate 2.4e6 --nfft 262144 --capture-s 0.11 \
        --freqs 2.5e6,5e6,10e6 --out ~/wwv-rtl.jsonl \
        > ~/wwv-rtl.log 2>&1 &
RTL_PID=$!
echo "    X310 pid $X310_PID (AM census 530-1700 kHz), dongle pid $RTL_PID (WWV 2.5/5/10, direct sampling)"
wait $X310_PID $RTL_PID
echo
echo "=== tonight finished $(date -Is) ==="
