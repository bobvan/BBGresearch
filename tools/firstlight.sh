#!/bin/bash
# firstlight.sh -- the short acceptance run after installing a node at a new site (Bob, 2026-09-30:
# "a short mid-day run after installation to make sure everything works").
#   firstlight.sh SITE "BBG0 antenna" "NESDR1 antenna" [CYCLES=3] [PERIOD=240]
# SITE is a label (FoB1), never an address -- positions are a NEVER row. Runs the standard nightscan plan on
# both dongles in parallel for CYCLES cycles with raw kept every cycle, then firstlight_check.py on each.
# Precondition (host-commissioning.md section 8): wall clock synced ON THIS NETWORK, PHC disciplined and
# SDP0/SDP1 armed with sdpout --align, both dongles enumerating, locks FREE. This script READS that state
# into the run record; it does not set any of it.
set -u
SITE=${1:?site label}; A0=${2:?BBG0 antenna}; A1=${3:?NESDR1 antenna}; CYC=${4:-3}; PER=${5:-240}
T=$(date -u +%Y%m%dT%H%MZ); R=~/survey_night/firstlight_${SITE}_$T; mkdir -p $R/BBG0 $R/NESDR1; cd $R
{ echo "firstlight $SITE $T"; date -u; timedatectl show -p NTPSynchronized; /usr/bin/ntpq -pn 2>/dev/null | awk 'NR>2 && $7>0' | wc -l | sed 's/^/ntp servers reached: /'
  echo "pins: $(cat /sys/class/ptp/ptp0/pins/* | tr '\n' ' ')"; echo "clock_name: $(cat /sys/class/ptp/ptp0/clock_name 2>/dev/null)"
  echo "dongles: $(lsusb | grep -c 0bda:2838)  dvb modules loaded: $(lsmod | grep -c 'rtl2832\|dvb_usb')  usbfs_mb: $(cat /sys/module/usbcore/parameters/usbfs_memory_mb)"
  df -h ~ | tail -1; pgrep -af "tm2servo|ts2phc" || echo "NO PHC SERVO PROCESS"; python3 ~/tools/radiolock.py --status; } | tee state.txt
# ⚠ pgrep needs -f above: tm2servo runs as `python3 -u .../tm2servo.py`, so the process NAME is python3 and a
# name-only pgrep printed "NO PHC SERVO PROCESS" at FoB1 first light (2026-10-01) on a host whose servo was
# running and converging. An acceptance script that reports a healthy precondition as absent is worse than
# one that omits the check, because the reader believes it.
NOTE="first light at $SITE: $CYC cycles of the standard plan, raw every cycle. State at launch in state.txt."
python3 ~/tools/nightscan.py --serial BBG0 --direct-branch 2 --lf 0.3 --hf 2.5,5,7.5,10,12.5 --antenna "$A0" \
  --cycles $CYC --period $PER --raw-every 1 --out $R/BBG0 --note "$NOTE" > $R/BBG0.log 2>&1 < /dev/null &
sleep 3
python3 ~/tools/nightscan.py --serial NESDR1 --direct-branch 2 --lf 0.3 --hf 2.5,5,7.5,10,12.5 --antenna "$A1" \
  --cycles $CYC --period $PER --raw-every 1 --out $R/NESDR1 --note "$NOTE NESDR1 on Q (direct=2)." > $R/NESDR1.log 2>&1 < /dev/null &
wait
for d in BBG0 NESDR1; do echo "== $d"; python3 ~/tools/firstlight_check.py $R/$d; done | tee verdict.txt
echo "run dir: $R"
