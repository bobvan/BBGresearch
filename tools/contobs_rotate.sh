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
# Segment names are validated against <Host>-<radio>-ch<N>-<YYYYmmddTHHMMSS>Z before anything touches them (Caleb's
# review: an out ending in '/' gave an empty name that would have pointed rsync at the whole standing dir).
# After rotation the raw lives ONLY on gt, at ~/contobs_archive/<host>/standing/<segment>/ -- point re-analyses there.
# Refuses if gt would drop below --gt-floor-gb free. One run at a time (flock). Log: <dst>/rotate.log.
#
#   contobs_rotate.sh --host newhat [--host madhat] [--dry-run] [--bwlimit 2000] [--min-age-min 30] [--gt-floor-gb 8]
#   cron on gt (Bob installs; 03:20 CDT, after the 24 h segment boundary at ~23:31Z, CDT = Z-5):
#     20 3 * * * $HOME/git/BBGresearch/tools/contobs_rotate.sh --host newhat --host madhat >> $HOME/contobs_archive/rotate-cron.log 2>&1
#   INSTALL: mkdir -p ~/contobs_archive first (the cron line's own log redirect needs it). Every run writes
#   ~/contobs_archive/rotate-status.json {t, rc, summary}; rc != 0 or a stale t is the alarm -- check it, or mail it.
#   Exit codes: 0 ok, 1 a failure/refusal (nothing unverified deleted), 2 usage, 3 lock held, 4 cannot create/open archive.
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
import re
NAME = re.compile(r"^(NewHat|MadHat)-[A-Za-z0-9]+-ch[0-9]+-[0-9]{8}T[0-9]{6}Z$")   # Caleb: validate BEFORE anything touches it
live = started - set(ended)                                        # a segment_start with no segment_end: NEVER rotated
for s, t in sorted(ended.items()):
    if not NAME.match(s): print(f"REFUSE-NAME {s!r}", file=sys.stderr); continue
    if s in live: continue
    if now - t >= minage: print(s)
' "$1" "$2"
}

if [ "${SELFTEST:-0}" = 1 ]; then
  now=1000000
  got=$(printf '%s\n' \
    '{"ev":"segment_start","out":"/x/A","t":1}' '{"ev":"segment_end","out":"/x/A","t":10}' \
    '{"ev":"segment_start","out":"/x/B","t":20}' '{"ev":"segment_end","out":"/x/B","t":999900}' \
    '{"ev":"segment_start","out":"/x/C","t":999950}' 'not json' | finished $now 30 2>/dev/null | tr '\n' ' ')
  A=NewHat-BBG0-ch33-20261019T000732Z
  got=$(printf '%s\n' \
    "{\"ev\":\"segment_start\",\"out\":\"/x/$A\",\"t\":1}" "{\"ev\":\"segment_end\",\"out\":\"/x/$A\",\"t\":10}" \
    '{"ev":"segment_start","out":"/x/MadHat-BBG2-ch33-20261022T043222Z","t":20}' '{"ev":"segment_end","out":"/x/MadHat-BBG2-ch33-20261022T043222Z","t":999900}' \
    '{"ev":"segment_start","out":"/x/MadHat-BBG2-ch33-20261028T210056Z","t":999950}' \
    '{"ev":"segment_end","out":"/x/","t":5}' '{"ev":"segment_end","out":"/x/../etc","t":5}' '{"ev":"segment_end","out":"/x/garbage name","t":5}' \
    'not json' | finished $now 30 2>/tmp/rot_selftest_err.$$ | tr '\n' ' ')
  nref=$(grep -c REFUSE-NAME /tmp/rot_selftest_err.$$); rm -f /tmp/rot_selftest_err.$$
  [ "$got" = "$A " ] && [ "$nref" = 3 ] && echo "selftest PASS: rotates only $A (ended long ago); skips one ended 100 s ago and the LIVE one; REFUSES 3 bad names ('', '..', 'garbage name')" \
    || { echo "selftest FAIL: got '$got' refused=$nref"; exit 1; }
  exit 0
fi
[ ${#HOSTS[@]} -gt 0 ] || { echo "need --host" >&2; exit 2; }
mkdir -p "$ARCH" || { echo "cannot create $ARCH" >&2; exit 4; }                  # Hardy R1: a first run must not fail silently
exec 9>"$ARCH/.rotate.lock" || { echo "cannot open lock $ARCH/.rotate.lock" >&2; exit 4; }
flock -n 9 || { echo "another rotation is running" >&2; exit 3; }
STATUS=$ARCH/rotate-status.json; summary=()                                       # Hardy R3: a failure must be VISIBLE
status() { printf '{"t": "%s", "rc": %d, "summary": "%s"}\n' "$(date -u +%FT%TZ)" "$1" "$(IFS='; '; echo "${summary[*]}" | sed 's/"/\\"/g')" > "$STATUS"; }
trap 'status ${rc_all:-9}' EXIT
rc_all=0
for H in "${HOSTS[@]}"; do
  DST=$ARCH/$H/standing; mkdir -p "$DST"; LOG=$DST/rotate.log
  log() { echo "$(date -u +%FT%TZ) [$H] $*" | tee -a "$LOG"; case "$*" in FAIL*|REFUSE*|WARN*) summary+=("[$H] $*");; esac; }   # Hardy: the alarm says WHY
  js=$(timeout 120 ssh -n "$H" "cat $BASE/standing.jsonl") || { log "FAIL: cannot read standing.jsonl"; rc_all=1; continue; }
  now=$(date +%s)
  segs=$(printf '%s\n' "$js" | finished "$now" "$MINAGE" 2>>"$LOG" | while read -r s; do timeout 60 ssh -n "$H" "[ -d $BASE/$s ]" && echo "$s"; done)
  orphans=$(printf '%s\n' "$js" | python3 -c '
import json, os, sys
now, lim = float(sys.argv[1]), float(sys.argv[2]); st, en = {}, set()
for l in sys.stdin:
    try: r = json.loads(l)
    except ValueError: continue
    o = os.path.basename(r.get("out") or "")
    if r.get("ev") == "segment_start" and o: st[o] = float(r.get("t", 0))
    if r.get("ev") == "segment_end" and o: en.add(o)
live = max(st, key=st.get) if st else None
print(" ".join(o for o, t in sorted(st.items()) if o not in en and o != live and now - t > lim))
' "$now" $((26 * 3600)))                                                   # Hardy R2: a SIGKILL/reboot/OOM leaves a start with no end
  [ -n "$orphans" ] && { log "WARN orphan segments (started, never ended, > 26 h old; NOT rotated -- check, then rotate by hand): $orphans"; summary+=("$H orphans: $orphans"); }
  [ -n "$segs" ] || { log "nothing to rotate"; summary+=("$H: nothing to rotate"); continue; }
  for s in $segs; do
    [[ $s =~ ^(NewHat|MadHat)-[A-Za-z0-9]+-ch[0-9]+-[0-9]{8}T[0-9]{6}Z$ ]] || { log "REFUSE bad segment name '$s'"; rc_all=1; continue; }
    sz=$(timeout 300 ssh -n "$H" "du -sk $BASE/$s | cut -f1") || { log "FAIL: du $s"; rc_all=1; break; }
    free=$(df -k --output=avail "$ARCH" | tail -1)
    if [ $(( free - sz )) -lt $(( FLOOR * 1024 * 1024 )) ]; then summary+=("$H REFUSE gt floor"); log "REFUSE $s: gt free $((free/1048576)) GB - $((sz/1048576)) GB < floor $FLOOR GB"; rc_all=1; break; fi
    if [ $DRY = 1 ]; then log "DRY-RUN would rotate $s ($((sz/1024)) MB)"; continue; fi
    log "rotate $s ($((sz/1024)) MB)"
    timeout 3600 ssh -n "$H" "cd $BASE && nice -n 19 ionice -c3 find '$s' -type f -print0 | sort -z | xargs -0 nice -n 19 ionice -c3 sha256sum" > "$DST/$s.sha256" \
      || { log "FAIL: host manifest $s"; rc_all=1; break; }
    rsync -a --bwlimit="$BW" "$H:$BASE/$s" "$DST/" || { log "FAIL: rsync $s"; rc_all=1; break; }
    if ! ( cd "$DST" && sha256sum -c --quiet "$s.sha256" ) >> "$LOG" 2>&1; then log "FAIL: verify $s -- NOTHING deleted"; rc_all=1; break; fi
    n_h=$(wc -l < "$DST/$s.sha256"); n_g=$(cd "$DST" && find "$s" -type f | wc -l)
    if [ "$n_h" -eq 0 ] || [ "$n_h" -ne "$n_g" ]; then log "FAIL: file count host=$n_h gt=$n_g -- NOTHING deleted"; rc_all=1; break; fi
    timeout 300 ssh -n "$H" "cd $BASE && rm -r -- '$s'" && { log "deleted on host: $s ($n_h files verified)"; summary+=("$H rotated $s"); } || { log "FAIL: delete $s"; rc_all=1; break; }
  done
  log "host disk: $(timeout 60 ssh -n "$H" 'df -h / | tail -1')"
done
exit $rc_all
