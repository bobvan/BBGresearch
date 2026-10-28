#!/bin/bash
# contobs_rotate.sh -- daily rotation of FINISHED contobs standing segments from a lab host to gt, verified by sha256,
# then deleted on the host (the lead, 2026-10-28; Bob: "write the daily rotation script for both hosts").
#
# WHY: a standing contobs run writes ~1.6 GB per 24 h segment; NewHat's disk guard stopped its run at 79 % on 10-25 and
# MadHat's would follow. Bob's storage rule: stream, keep what we refer back to -- on gt, not on the SD card.
#
# RUNS ON gt (it holds the ssh keys to the hosts) and PULLS. Per host:
#   1. finished segments = directories named in a segment_end row of <base>/standing.jsonl that still exist, ended at
#      least --min-age-min ago. The live segment (a segment_start with no segment_end) is NEVER touched.
#   2. sha256 manifest made ON THE HOST (nice/ionice), rsync to gt at --bwlimit, sha256 -c on gt.
#   3. delete on the host ONLY that segment, ONLY if every file verified and the file counts match. Any failure
#      deletes nothing and exits non-zero.
# Refuses if gt would drop below --gt-floor-gb free. One run at a time (flock). Log: <dst>/rotate.log.
#
#   contobs_rotate.sh --host newhat [--host madhat] [--dry-run] [--bwlimit 2000] [--min-age-min 30] [--gt-floor-gb 8]
#   cron on gt (Bob installs; 03:20 CDT, after the 24 h segment boundary at ~23:31Z, CDT = Z-5):
#     20 3 * * * $HOME/git/BBGresearch/tools/contobs_rotate.sh --host newhat --host madhat >> $HOME/contobs_archive/rotate-cron.log 2>&1
#   contobs_rotate.sh --selftest     (runs the selection logic against a constructed standing.jsonl; no ssh)
set -u
HOSTS=(); DRY=0; BW=2000; MINAGE=30; FLOOR=8; BASE=/home/bob/contobs/standing; ARCH=$HOME/contobs_archive
while [ $# -gt 0 ]; do case "$1" in
  --host) HOSTS+=("$2"); shift 2;; --dry-run) DRY=1; shift;; --bwlimit) BW="$2"; shift 2;;
  --min-age-min) MINAGE="$2"; shift 2;; --gt-floor-gb) FLOOR="$2"; shift 2;; --base) BASE="$2"; shift 2;;
  --selftest) SELFTEST=1; shift;; -h|--help) sed -n 2,22p "$0"; exit 0;; *) echo "unknown arg $1" >&2; exit 2;; esac; done

# finished(<standing.jsonl text on stdin>, now, minage) -> segment basenames that ended >= minage ago, one per line
finished() {
  python3 -c '
import json, os, sys
now, minage = float(sys.argv[1]), float(sys.argv[2]) * 60
started, ended = set(), {}
for line in sys.stdin:
    try: r = json.loads(line)
    except ValueError: continue
    if r.get("ev") == "segment_start" and r.get("out"): started.add(os.path.basename(r["out"]))
    if r.get("ev") == "segment_end" and r.get("out"): ended[os.path.basename(r["out"])] = float(r.get("t", 0))
for s, t in sorted(ended.items()):
    if now - t >= minage: print(s)
' "$1" "$2"
}

if [ "${SELFTEST:-0}" = 1 ]; then
  now=1000000
  got=$(printf '%s\n' \
    '{"ev":"segment_start","out":"/x/A","t":1}' '{"ev":"segment_end","out":"/x/A","t":10}' \
    '{"ev":"segment_start","out":"/x/B","t":20}' '{"ev":"segment_end","out":"/x/B","t":999900}' \
    '{"ev":"segment_start","out":"/x/C","t":999950}' 'not json' | finished $now 30 | tr '\n' ' ')
  [ "$got" = "A " ] && echo "selftest PASS: rotates A (ended long ago); skips B (ended 100 s ago) and C (live)" \
    || { echo "selftest FAIL: got '$got'"; exit 1; }
  exit 0
fi
[ ${#HOSTS[@]} -gt 0 ] || { echo "need --host" >&2; exit 2; }
exec 9>"$ARCH/.rotate.lock"; flock -n 9 || { echo "another rotation is running" >&2; exit 3; }
rc_all=0
for H in "${HOSTS[@]}"; do
  DST=$ARCH/$H/standing; mkdir -p "$DST"; LOG=$DST/rotate.log
  log() { echo "$(date -u +%FT%TZ) [$H] $*" | tee -a "$LOG"; }
  js=$(timeout 120 ssh -n "$H" "cat $BASE/standing.jsonl") || { log "FAIL: cannot read standing.jsonl"; rc_all=1; continue; }
  now=$(date +%s)
  segs=$(printf '%s\n' "$js" | finished "$now" "$MINAGE" | while read -r s; do timeout 60 ssh -n "$H" "[ -d $BASE/$s ]" && echo "$s"; done)
  [ -n "$segs" ] || { log "nothing to rotate"; continue; }
  for s in $segs; do
    sz=$(timeout 300 ssh -n "$H" "du -sk $BASE/$s | cut -f1") || { log "FAIL: du $s"; rc_all=1; break; }
    free=$(df -k --output=avail "$ARCH" | tail -1)
    if [ $(( free - sz )) -lt $(( FLOOR * 1024 * 1024 )) ]; then log "REFUSE $s: gt free $((free/1048576)) GB - $((sz/1048576)) GB < floor $FLOOR GB"; rc_all=1; break; fi
    if [ $DRY = 1 ]; then log "DRY-RUN would rotate $s ($((sz/1024)) MB)"; continue; fi
    log "rotate $s ($((sz/1024)) MB)"
    timeout 3600 ssh -n "$H" "cd $BASE && nice -n 19 ionice -c3 find '$s' -type f -print0 | sort -z | xargs -0 nice -n 19 ionice -c3 sha256sum" > "$DST/$s.sha256" \
      || { log "FAIL: host manifest $s"; rc_all=1; break; }
    rsync -a --bwlimit="$BW" "$H:$BASE/$s" "$DST/" || { log "FAIL: rsync $s"; rc_all=1; break; }
    if ! ( cd "$DST" && sha256sum -c --quiet "$s.sha256" ) >> "$LOG" 2>&1; then log "FAIL: verify $s -- NOTHING deleted"; rc_all=1; break; fi
    n_h=$(wc -l < "$DST/$s.sha256"); n_g=$(cd "$DST" && find "$s" -type f | wc -l)
    if [ "$n_h" -eq 0 ] || [ "$n_h" -ne "$n_g" ]; then log "FAIL: file count host=$n_h gt=$n_g -- NOTHING deleted"; rc_all=1; break; fi
    timeout 300 ssh -n "$H" "cd $BASE && rm -r -- '$s'" && log "deleted on host: $s ($n_h files verified)" || { log "FAIL: delete $s"; rc_all=1; break; }
  done
  log "host disk: $(timeout 60 ssh -n "$H" 'df -h / | tail -1')"
done
exit $rc_all
