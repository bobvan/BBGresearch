#!/bin/bash
# Keep NewHat's PHC disciplined across tm2servo's own run-duration expiry.
#
# WHY A SUPERVISOR AND NOT A LONGER RUN: tm2servo DERIVES ITS GAINS FROM `secs`
# (run 36000 -> kp=0.044 ki=0.001). A longer duration gives SOFTER gains, and standing
# error on a frequency ramp goes as ramp/ki, so "run it longer" is measurably worse at
# tracking a dawn. Holding secs at the characterised 36000 and relaunching is the only way
# to keep the configuration constant. bbgld must take gains EXPLICITLY -- see
# docs/design/bbgld-phc-discipline-lessons.md lesson 10a.
#
# ⚠ REQUIRES sudo: /dev/ptp0 is root-only. The first version of this script omitted it and
# entered a 5-second CRASH LOOP, appending a traceback to the servo log every iteration --
# a supervisor with no fast-fail detection converts one loud failure into unbounded noise.
# Hence the consecutive-failure bail-out below.
P=/dev/serial/by-id/usb-u-blox_AG_-_www.u-blox.com_u-blox_GNSS_receiver-if00
LOG=/home/bob/tm2servo-conv.log
fails=0
while true; do
  echo "=== supervisor: starting tm2servo run 36000 at $(date -u +%Y-%m-%dT%H:%M:%SZ) ===" >> "$LOG"
  start=$(date +%s)
  # 2026-10-03 (lead): persist the per-sample CSV tm2servo already produces when LOG is set --
  # t,phase_ns,freq_ppb,flags,timeBase,valid,accEst -- so accEst and the DENSE error series exist.
  # The stdout log above prints 1-in-5 outside +-100 ns and drops accEst entirely (computed-then-dropped).
  CSV=/home/bob/tm2servo-$(date -u +%Y%m%dT%H%M%SZ).csv
  echo "=== supervisor: per-sample CSV -> $CSV ===" >> "$LOG"
  sudo env LOG="$CSV" python3 -u /home/bob/tools/tm2servo.py /dev/ptp0 "$P" run 36000 >> "$LOG" 2>&1
  rc=$?; dur=$(( $(date +%s) - start ))
  echo "=== supervisor: tm2servo exited rc=$rc after ${dur}s at $(date -u +%Y-%m-%dT%H:%M:%SZ) ===" >> "$LOG"
  if [ "$dur" -lt 120 ]; then
    fails=$((fails+1))
    if [ "$fails" -ge 3 ]; then
      echo "=== supervisor: GIVING UP after $fails failures in under 120s each. PHC is NOT disciplined. ===" >> "$LOG"
      exit 1
    fi
    sleep 30
  else
    fails=0
    sleep 5
  fi
done
