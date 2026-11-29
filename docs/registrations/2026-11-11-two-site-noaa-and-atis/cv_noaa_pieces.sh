#!/bin/bash
# Two-site NOAA reception (tier A, REGISTRATION c46608a2 + AMENDMENT-1). Revised 2026-11-11 for the lead's NewHat review.
# usage: cv_noaa_pieces.sh SERIAL LABEL START_UTC N_PIECES DEADLINE_UTC
#   e.g. cv_noaa_pieces.sh NESDR2 FoB1 2026-11-12T00:30:00Z 18 2026-11-12T02:00:00Z
# Captures 5-min pieces at 240 kS/s, 162.475 MHz, gain 29.7 dB, to /dev/shm/cv_noaa (RAM; SD budget), one rtl_sdr run per
# piece under the serial's radiolock (~/bbg/prod/tools). Before EACH piece:
#   - waits while /dev/shm/cv_noaa/HOLD exists (the lead's watchdog), logging, checking every 30 s;
#   - refuses to start while a FINISHED piece (its .json written) is still waiting to be pulled by gt (backlog), logging and
#     retrying every 30 s; so at most one piece being written plus none waiting, i.e. <= 144 MB of this run in RAM;
#   - starts a piece only if now + 300 s <= DEADLINE_UTC, so no piece holds the radio past the deadline.
# Never deletes anything (gt's noaa_follow.py removes pulled pieces).
set -u
SER=$1; LBL=$2; START=$3; N=$4; DEADLINE=$5
OUT=/dev/shm/cv_noaa; mkdir -p "$OUT"; LOG=$OUT/${LBL}_pieces.log
dl=$(date -u -d "$DEADLINE" +%s); st=$(date -u -d "$START" +%s)
log() { echo "$(date -u +%FT%TZ) $*" >> "$LOG"; }
while [ "$(date -u +%s)" -lt "$st" ]; do sleep 5; done
i=0
while [ "$i" -lt "$N" ]; do
  if [ $(( $(date -u +%s) + 300 )) -gt "$dl" ]; then log "remaining window too short for piece $i (needs 300 s before the deadline); stop"; exit 0; fi
  if [ -e "$OUT/HOLD" ]; then log "HOLD present; piece $i waits"; sleep 30; continue; fi
  backlog=$(ls "$OUT"/${LBL}_noaa_*_p*.json 2>/dev/null | wc -l)
  if [ "$backlog" -gt 0 ]; then log "backlog: $backlog finished piece(s) not yet pulled; piece $i waits"; sleep 30; continue; fi
  T=$(date -u +%Y%m%dT%H%M%SZ); B="$OUT/${LBL}_noaa_${T}_p$(printf %02d "$i")"
  PYTHONPATH=$HOME/bbg/prod/tools python3 - "$SER" "$LBL" "$B" "$i" <<'PY'
import subprocess, sys, json, time
from radiolock import radio
ser, lbl, b, i = sys.argv[1:5]
t0 = time.time()
with radio("survey", f"cv NOAA piece {i} ({lbl})", device=f"rtl-{ser}"):
    rc = subprocess.run(["rtl_sdr", "-d", ser, "-f", "162475000", "-s", "240000", "-g", "29.7", "-n", str(240000 * 300), b + ".u8"],
                        stderr=open(b + ".stderr", "w")).returncode
json.dump(dict(serial=ser, site=lbl, fc=162475000, fs=240000, gain=29.7, secs=300, t_start=t0, t_end=time.time(), rc=rc),
          open(b + ".json", "w"))
PY
  log "piece $i written: $(basename "$B")"
  i=$((i + 1))
done
log "all $N pieces done"
