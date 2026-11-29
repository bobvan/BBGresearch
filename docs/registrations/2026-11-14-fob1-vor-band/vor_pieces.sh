#!/bin/bash
# FoB1 VOR-band reception pieces (Survey, 2026-11-14). A PARAMETERISED VARIANT of cv_noaa_pieces.sh (the lead's NewHat review,
# 2026-11-11): the HOLD, backlog and deadline rules are unchanged; only the tune list, rate, length and gain are arguments.
# usage: vor_pieces.sh SERIAL LABEL DEADLINE_UTC RATE SECS GAIN FC1 [FC2 ...]
#   e.g. vor_pieces.sh NESDR2 FoB1 2026-11-14T16:00:00Z 2048000 60 29.7 109025000 111025000 113025000 115025000 117025000
# One rtl_sdr run per tune, to /dev/shm/vor_fob1 (RAM; SD budget), under the serial's radiolock (~/bbg/prod/tools). Before EACH piece:
#   - waits while /dev/shm/vor_fob1/HOLD exists (a MANUAL stop: no watchdog watches this directory), checking every 30 s;
#   - waits unless /dev/shm has at least the piece's size + 300 MB available (/dev/shm is also bbgld's spool; the lead, 11-14);
#   - refuses to start while a FINISHED piece (its .json written) still waits to be pulled, so at most one piece being
#     written plus none waiting: RATE x 2 x SECS bytes of this run in RAM (246 MB at the example's settings);
#   - starts a piece only if now + SECS <= DEADLINE_UTC.
# Never deletes anything (gt's vor_follow.py removes pulled pieces).
set -u
SER=$1; LBL=$2; DEADLINE=$3; RATE=$4; SECS=$5; GAIN=$6; shift 6
OUT=/dev/shm/vor_fob1; mkdir -p "$OUT"; LOG=$OUT/${LBL}_pieces.log
case "$RATE$SECS" in *[!0-9]*) echo "RATE and SECS must be integers"; exit 2;; esac
FLOOR=300000000
bytes=$(( RATE * 2 * SECS )); [ "$bytes" -le 300000000 ] || { echo "refusing: a piece of $bytes bytes exceeds 300 MB"; exit 2; }
dl=$(date -u -d "$DEADLINE" +%s) || exit 2
log() { echo "$(date -u +%FT%TZ) $*" >> "$LOG"; }
i=0
for FC in "$@"; do
  case "$FC" in *[!0-9]*) log "bad tune $FC; stop"; exit 2;; esac
  while :; do
    if [ $(( $(date -u +%s) + SECS )) -gt "$dl" ]; then log "remaining window too short for piece $i ($FC Hz); stop"; exit 0; fi
    if [ -e "$OUT/HOLD" ]; then log "HOLD present; piece $i waits"; sleep 30; continue; fi
    backlog=$(ls "$OUT"/${LBL}_vor_*_p*.json 2>/dev/null | wc -l)
    if [ "$backlog" -gt 0 ]; then log "backlog: $backlog finished piece(s) not yet pulled; piece $i waits"; sleep 30; continue; fi
    avail=$(df --output=avail -B1 /dev/shm | tail -1 | tr -d ' ')
    case "$avail" in ''|*[!0-9]*) log "cannot read /dev/shm free space ('$avail'); piece $i waits"; sleep 30; continue;; esac
    if [ "$avail" -lt $(( bytes + FLOOR )) ]; then log "RAM: $avail bytes free in /dev/shm, need $(( bytes + FLOOR )); piece $i waits"; sleep 30; continue; fi
    break
  done
  T=$(date -u +%Y%m%dT%H%M%SZ); B="$OUT/${LBL}_vor_${T}_p$(printf %02d "$i")"
  PYTHONPATH=$HOME/bbg/prod/tools python3 - "$SER" "$LBL" "$B" "$i" "$FC" "$RATE" "$SECS" "$GAIN" <<'PY'
import subprocess, sys, json, time
try:
    from radiolock import radio
except Exception as e:
    print(f"radiolock import failed: {e}", file=sys.stderr); sys.exit(3)
ser, lbl, b, i, fc, rate, secs, gain = sys.argv[1:9]
t0 = time.time(); rc = None
with radio("survey", f"FoB1 VOR-band piece {i} ({fc} Hz)", device=f"rtl-{ser}"):
    rc = subprocess.run(["rtl_sdr", "-d", ser, "-f", fc, "-s", rate, "-g", gain, "-n", str(int(rate) * int(secs)), b + ".u8"],
                        stderr=open(b + ".stderr", "w")).returncode
json.dump(dict(serial=ser, site=lbl, fc=int(fc), fs=int(rate), gain=float(gain), secs=int(secs), t_start=t0, t_end=time.time(), rc=rc),
          open(b + ".json", "w"))
sys.exit(0 if rc == 0 else 4)
PY
  st=$?
  if [ "$st" -eq 0 ]; then log "piece $i written: $(basename "$B") (rtl_sdr rc 0)"
  elif [ "$st" -eq 4 ]; then log "piece $i: rtl_sdr FAILED (see $(basename "$B").stderr and .json); continuing"
  else log "piece $i: the capture step exited $st with no piece (lock refused or radiolock missing); STOP"; exit 1; fi
  i=$((i + 1))
done
log "all $i pieces done"
