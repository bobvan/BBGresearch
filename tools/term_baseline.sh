#!/bin/bash
# Terminated baselines for BBG0 and NESDR1, as the COMPRESSION-FREE ANCHOR for Survey's night run.
# Caleb, 2026-09-27. Run ON NewHat, after a 50 ohm load is fitted in place of each whip.
#
# WHY THIS IS nightscan.py AND NOT A NEW TOOL. The anchor is only an anchor if its statistics are
# the SAME statistics: same rate, same 1048576 samples, same Welch 2048-pt Hann (1000 Hz bins),
# same DC mask and 10% edge gate, same median_dbp. A second implementation of a statistic is a
# second implementation and it will diverge -- and the failure would be silent, because both
# numbers would look like floors in dB(P). So this reuses Survey's tool unchanged and passes
# --antenna, which nightscan records VERBATIM. Nothing here is a reimplementation.
#
# WHAT IT BUYS. In direct sampling the RTL2832's ADC integrates 0-14.4 MHz with no preselector, so
# MF broadcast energy compresses BBG0's HF rows while their own clip_frac reads ~0. With a 50 ohm
# load there is no MF energy on the converter at all, so these floors are UNCOMPRESSED:
#     compression(f) = median_dbp(night, f) - median_dbp(terminated, f)
# at 2.5 / 5 / 7.5 / 10 / 12.5 MHz. That turns the "lower bound on a compressed front end" caveat
# into a number. It is also the birdie sweep: with no antenna, every peak that remains is internal.
#
# ⚠ TWO PRECONDITIONS, BOTH ASSERTED BELOW RATHER THAN TRUSTED.
#   1. Survey's night run must be finished or stopped -- it holds both dongle locks.
#   2. The load must actually be fitted. A capture labelled "terminated" that was taken on a whip
#      is worse than no capture, because it becomes the reference everything else is diffed
#      against. So the label is a REQUIRED ARGUMENT naming what was physically done, and there is
#      no default. Same rule as a declared pad value: a claim about hardware needs a human to make
#      it, in the record, at the time.
set -u
T=~/tools
OUT=~/survey_night/term1
WHO=caleb

if [ $# -lt 1 ]; then
  echo "usage: $0 '<what you physically fitted, e.g. 50 ohm SMA load in place of both whips, Bob 07:40 CDT>'"
  echo "  The string is recorded VERBATIM as the antenna claim on every capture. No default."
  exit 2
fi
CLAIM="$1"
case "$CLAIM" in
  *50*|*load*|*term*) : ;;
  *) echo "!! the claim does not mention a load or a terminator: $CLAIM"
     echo "   Refusing -- this run's whole value is that its label is true."; exit 2 ;;
esac

# ---- VERIFY THE STATISTIC, do not trust the version string ----------------------------------
# compression(f) = median_dbp(run1,f) - median_dbp(term1,f) is only valid if median_dbp means the
# SAME THING in both runs. run1 ran nightscan.py md5 1c6255eaee2b; Survey intends to deploy a newer
# copy after 12:15Z and states analyse() is byte-identical between them. That is a claim about a
# tool, and a claim about a tool needs a verification path exactly like a claim about a pad does.
# So hash the analyse() FUNCTION BODY -- not the file, because the file legitimately changes (a
# retry-record fix, the rbw_hz field) without touching the statistic. Reference value taken from
# the copy run1 is actually running, read 2026-09-27 04:5xZ on NewHat.
# An ALLOWLIST of analyse() body hashes verified equivalent for median_dbp, each earned by an
# inspected diff -- NOT widened until it passes.
#   6b2b4e87c9330a4b  2017 B  run1's code (== committed 9807a74). run1's own file, host-only md5
#                             1c6255ea, was overwritten 11:38Z and is GONE; its analyse() survives
#                             only because it was byte-identical to 9807a74's.
#   093a552dd9548a10  2077 B  run2 / current (b1d01b4, 3191fb8). Differs from the above by EXACTLY
#                             ONE LINE, purely additive: "rbw_hz", "nfft", "window" appended to the
#                             out dict. Nothing feeding median_dbp, dc_dbp, occupied_frac_* or the
#                             peak list changes. Diffed 2026-09-27; median_dbp is the same number.
# Note for the record: that line is the RBW field I asked Survey for, so this guard's first real
# firing was on a change I requested. A guard that only ever fires on other people's changes has
# not been tested.
ANALYSE_SHA_OK="6b2b4e87c9330a4b 093a552dd9548a10"
read -r FMD5 ASHA <<EOF
$(python3 - <<'PY'
import hashlib, re
src = open("/home/bob/tools/nightscan.py").read()
m = re.search(r"^def analyse\(.*?(?=^def )", src, re.S | re.M)
print(hashlib.md5(src.encode()).hexdigest()[:12],
      hashlib.sha256(m.group(0).encode()).hexdigest()[:16] if m else "NO-ANALYSE-FOUND")
PY
)
EOF
echo "== statistic check =="
echo "  nightscan.py file md5   $FMD5   (run1 ran 1c6255eaee2b)"
echo "  analyse() body sha      $ASHA"
  echo "  verified-equivalent:    $ANALYSE_SHA_OK"
case " $ANALYSE_SHA_OK " in
  *" $ASHA "*)
    VERIFY="analyse() body sha $ASHA is on the verified-equivalent list: median_dbp is the same computation as run1/run2, compression(f) is like-for-like (VERIFIED by diff, not assumed)"
    echo "  -> ON THE VERIFIED LIST. median_dbp is the same computation; the subtraction is like-for-like."
    ;;
  *)
    # UNVERIFIED IS NOT THE SAME AS INVALID, and the first version of this message conflated them.
    # It said "may not mean the same thing ... do not subtract", which reads as a verdict on the
    # data when it is a statement about what has been CHECKED. The only real firing so far was a
    # one-line additive change that left median_dbp untouched -- so a message that implies the
    # comparison is broken would have retired a good comparison.
    VERIFY="⚠ analyse() body sha $ASHA is NOT on the verified-equivalent list ($ANALYSE_SHA_OK) -- like-for-like with run1/run2 is UNVERIFIED (not disproved); resolve by diffing analyse() before subtracting summaries"
    echo "  ** NOT ON THE LIST. This means UNVERIFIED, not wrong."
    echo "     Resolve it, do not guess: diff this analyse() against a known-good version and look"
    echo "     at whether anything feeding median_dbp moved. Additive output fields are harmless;"
    echo "     a change to the mask, the edge gate, the window or the median is not."
    echo "       git show 9807a74:tools/nightscan.py   # analyse() sha 6b2b4e87c9330a4b, run1's"
    echo "     If the statistic is untouched, add the hash to ANALYSE_SHA_OK with the diff as its"
    echo "     justification. Raw is retained both sides either way, so nothing is lost."
    echo "     Recorded in the note so nobody diffs the summaries unknowingly."
    ;;
esac

echo "== preconditions =="
BUSY=$(python3 $T/radiolock.py --status | grep -E 'rtl-(BBG0|NESDR1)' | grep -v FREE || true)
if [ -n "$BUSY" ]; then
  echo "!! a dongle is still HELD -- Survey's night run has not ended:"; echo "$BUSY"
  # DERIVE the STOP path from the RUNNING process, never hardcode a run name. The first version
  # said run1; by the time it first mattered the live run was run2, so it pointed at a directory
  # whose STOP file nothing was watching. A path to shared state that is written down goes stale
  # exactly when it is needed.
  # Read argv from /proc for the PYTHON processes only. Matching pgrep's text also matched the
  # launcher shell, whose command line carries an UNEXPANDED "~/..." -- so the same directory
  # printed twice, once as ~ and once as /home/bob. A process list is not a process.
  for OUTD in $(for pid in $(pgrep -f nightscan.py); do
        [ "$(cat /proc/$pid/comm 2>/dev/null)" = python3 ] || continue
        tr '\0' '\n' < /proc/$pid/cmdline 2>/dev/null | awk '/^--out$/{getline; print}'
      done | xargs -r -n1 dirname | sort -u); do
    echo "   Stop it first:  touch $OUTD/STOP   (then wait one tune)"
  done
  exit 1
fi
echo "  both dongle locks FREE"
python3 $T/radiolock.py --status | grep -E 'rtl-(BBG0|NESDR1)|comb'
echo "  pins (read, not touched): $(cat /sys/class/ptp/ptp0/pins/* | tr '\n' ' ')"
echo "  PHC clock_name: $(cat /sys/class/ptp/ptp0/clock_name)"
echo "  disk: $(df -h --output=avail ~ | tail -1 | tr -d ' ') free"
mkdir -p $OUT

# 3 cycles so every figure is a median of 3, not a single capture -- a single MF/HF capture spreads
# 4-6 dB and a single-shot bracket has already called a working leg broken (2026-09-22).
# --raw-every 1 keeps the raw for EVERY tune: this is the one receiver measurement that is exactly
# reproducible later, so it must be re-analysable at a DIFFERENT RBW without re-fitting the load.
# --hf lists match each dongle's night plan exactly (BBG0 five tunes, NESDR1 two).
COMMON="--gain 29.7 --rate 2.048e6 --nsamp 1048576 --period 90 --raw-every 1 --cycles 3 --who $WHO"
NOTE="$VERIFY | Terminated baseline, the compression-free anchor for run1's direct-sampling floors (Caleb). Same nightscan.py, same rate/nsamp/nfft/gating as run1, so median_dbp is directly diffable: compression = run1 median - this median at each HF tune. Also the birdie sweep: with no antenna every remaining peak is internal."

echo; echo "== BBG0 (Blog V3, Q branch) =="
python3 $T/nightscan.py --serial BBG0   --direct-branch 2 --hf 2.5,5,7.5,10,12.5 \
  --antenna "$CLAIM" --out $OUT/BBG0   --note "$NOTE" $COMMON
echo; echo "== NESDR1 (NooElec SMArt v5, I branch) =="
python3 $T/nightscan.py --serial NESDR1 --direct-branch 1 --hf 5,10 \
  --antenna "$CLAIM" --out $OUT/NESDR1 --note "$NOTE" $COMMON

echo; echo "== done =="
echo "  $OUT/{BBG0,NESDR1}/scan.jsonl   pins/clock_name are in each meta record"
echo "  pins after (read, not touched): $(cat /sys/class/ptp/ptp0/pins/* | tr '\n' ' ')"
echo "  Expect SDP0 '2 0' and SDP1 '2 1'. Anything else means something called igb_reset -- the"
echo "  pin dump is DRIVER state and any reset zeroes TSAUXC/TSSDP while it keeps printing PEROUT."
