#!/bin/bash
# contobs_dailyarchive.sh -- run ON gt from cron (Bob's standing go, 2026-11-11): for each measurement host, archive every
# contobs segment that contobs itself has logged as FINISHED (a segment_end event in ~/contobs/standing.log) to
# /exp/lead/contobs_archive/<host>/standing/ (gt's BULK tier, since 2026-11-13; was ~/contobs_archive), verify every file by
# sha256 on gt, and only then delete that one segment on the host.
# Why: contobs writes ~1.5 GB/day and stops itself at 78 % disk (MadHat 11-11 04:01Z, 3 days after a manual archive).
# Guards (each from a failure on this project):
#   * only segments with a segment_end in the host's own log -- never the one being written;
#   * empty or unreadable directories are skipped and LEFT (an empty find once made sha256sum read stdin and hang);
#   * the manifest's line count must equal the host's file count; sha256 is checked on gt with stdin closed;
#   * deletion is one literal segment path, by name pattern only, after verification;
#   * refuses to start unless /exp is the REAL mount (`mountpoint -q`): off Deca, gt's /exp is a root-owned 0555 dir,
#     and writing to /home instead would fill the replicated tier.  Nothing is deleted on a host unless its copy is on /exp;
#   * refuses to start if /exp has < 20 GB free; one host's failure never stops the other;
#   * SKIPS A HOST FOR THE NIGHT while anyone but its standing users holds a radio there (radiolock --status: any HELD
#     line other than bbgld's worker and contobs's own), and also when that status cannot be read.  2026-11-15: this
#     job's hashing and copying of a 379-file segment at 05:30Z cost Survey's 2 h X310 track on MadHat one overflow and
#     297,109 samples at 05:30:41.9Z.  The finished segments wait for the next night; FORCE=1 overrides.  The host-side
#     hashing also runs at idle CPU and I/O priority.  `contobs_dailyarchive.sh --selftest` fires the guard on canned status text.
#   * ...BUT NOT WHEN THE CARD IS NEARLY FULL (2026-12-02): skipping protects one capture; a full card stops contobs for
#     everyone.  Twice the skip let a card reach contobs's 78 % stop: 11-26 (usrp held by the tie blocks) and 12-01 (the
#     rspduo lock happened to be held for a 70 s capture at 05:30Z; contobs was down 13.6 h).  So: at or above
#     OVERRIDE_PCT (75 %) the host is archived even while a radio is held, and the log says so.  Cron runs this twice a
#     day, so a skipped host gets a second chance 12 h later.
# Log: /exp/lead/contobs_archive/<host>/standing/rotate.log (one line per action, UTC).  DRY=1 prints what it would archive and touches nothing.
set -u
PATH=/usr/local/bin:/usr/bin:/bin
MINFREE_GB=20
OVERRIDE_PCT=${CONTOBS_OVERRIDE_PCT:-75}
ROOT=${CONTOBS_ARCHIVE_ROOT:-/exp/lead/contobs_archive}
mountpoint -q /exp || { echo "$(date -u +%FT%TZ) /exp is not mounted (gt off Deca?): nothing archived" >&2; exit 1; }
[ -d "$ROOT" ] && [ -w "$ROOT" ] || { echo "$(date -u +%FT%TZ) $ROOT missing or not writable: nothing archived" >&2; exit 1; }
declare -A PREFIX=([madhat]=MadHat [newhat]=NewHat)
# radiolock --status lines on stdin -> the holders that make this host BUSY for our purposes (stdout; empty = not busy)
busy_holders(){ grep -E '[[:space:]]HELD[[:space:]]' | grep -vE 'bbgld worker for |contobs ch[0-9]+ continuous' ; }
# decide BUSYLINE DISKPCT -> go | skip | override   (busy and the card below OVERRIDE_PCT: skip; busy and at/above it: override)
decide(){ if [ -z "$1" ]; then echo go; elif [ "${2:-0}" -ge "$OVERRIDE_PCT" ] 2>/dev/null; then echo override; else echo skip; fi; }
if [ "${1:-}" = "--selftest" ]; then
  quiet='  rtl-BBG2     HELD  lead on MadHat pid 1, 3.0 min: contobs ch33 continuous
  rtl-NANO1    HELD  bbgld on MadHat pid 2, 9.0 min: bbgld worker for rtl-NANO1
  usrp         FREE'
  busy="$quiet"'
  usrp         HELD  survey on MadHat pid 3, 0.7 min: x310track track WBX TX/RX 192.609 MHz'
  dongle='  rtl-NESDR2   HELD  survey on NewHat pid 4, 0.2 min: FoB1 VOR-band piece 0 (117025000 Hz)'
  [ -z "$(echo "$quiet" | busy_holders)" ] || { echo "selftest FAILED: standing users alone read as busy"; exit 1; }
  [ -n "$(echo "$busy" | busy_holders)" ] || { echo "selftest FAILED: a held usrp did not read as busy"; exit 1; }
  [ -n "$(echo "$dongle" | busy_holders)" ] || { echo "selftest FAILED: a held dongle did not read as busy"; exit 1; }
  [ -z "$(printf "" | busy_holders)" ] || { echo "selftest FAILED: empty status read as busy"; exit 1; }
  [ "$(decide "" 77)" = go ] && [ "$(decide "x HELD y" 60)" = skip ] && [ "$(decide "x HELD y" $OVERRIDE_PCT)" = override ] && [ "$(decide "x HELD y" 77)" = override ] && [ "$(decide "x HELD y" "")" = skip ] \
    || { echo "selftest FAILED: decide() (go / skip / override at $OVERRIDE_PCT %)"; exit 1; }
  echo "selftest OK: standing users are not busy; a held usrp and a held dongle are; a busy host is skipped below $OVERRIDE_PCT % of card and archived at or above it (an EMPTY status is handled by the caller as unreadable)"; exit 0
fi
free_gb=$(df -BG --output=avail "$ROOT" | tail -1 | tr -dc 0-9)
for h in madhat newhat; do
  A=$ROOT/$h/standing; mkdir -p "$A"; L=$A/rotate.log
  log(){ echo "$(date -u +%FT%TZ) [daily] $*" >> "$L"; }
  [ "${free_gb:-0}" -ge $MINFREE_GB ] || { log "$ROOT has ${free_gb} GB free (< $MINFREE_GB): nothing archived"; continue; }
  P=${PREFIX[$h]}
  if [ -z "${FORCE:-}" ]; then
    st=$(ssh -o BatchMode=yes -o ConnectTimeout=60 $h 'python3 ~/bbg/prod/tools/radiolock.py --status' 2>/dev/null)
    if ! echo "$st" | grep -qE '[[:space:]](HELD|FREE)'; then log "$h: radio status unreadable; skipped for tonight (FORCE=1 overrides)"; [ -n "${DRY:-}" ] && echo "DRY $h: skipped, status unreadable"; continue; fi
    bh=$(echo "$st" | busy_holders | head -1)
    pct=$(ssh -o BatchMode=yes -o ConnectTimeout=60 $h 'df --output=pcent / | tail -1' 2>/dev/null | tr -dc 0-9)
    case "$(decide "$bh" "$pct")" in
      skip) log "$h: a radio is in use ($(echo $bh | cut -c1-110)); card at ${pct:-?} % (< $OVERRIDE_PCT): skipped this run"; [ -n "${DRY:-}" ] && echo "DRY $h: skipped, radio in use: $(echo $bh | cut -c1-90)"; continue;;
      override) log "$h: a radio is in use ($(echo $bh | cut -c1-110)) BUT the card is at $pct % (>= $OVERRIDE_PCT): archiving anyway, so that contobs is not stopped at 78 %"; [ -n "${DRY:-}" ] && echo "DRY $h: OVERRIDE, card at $pct %";;
    esac
  fi
  DONE=$(ssh -o BatchMode=yes -o ConnectTimeout=60 $h "grep '\"segment_end\"' ~/contobs/standing.log 2>/dev/null | grep -oE '$P-[A-Za-z0-9]+-ch[0-9]+-20[0-9]{6}T[0-9]{6}Z' | sort -u") \
    || { log "$h: unreachable or no standing.log; skipped"; continue; }
  PRESENT=$(ssh -o BatchMode=yes -o ConnectTimeout=60 $h "cd ~/contobs/standing 2>/dev/null && ls -d $P-* 2>/dev/null") || PRESENT=""
  for s in $DONE; do
    echo "$PRESENT" | grep -qx "$s" || continue                         # already archived (or never here)
    case "$s" in $P-*-ch[0-9]*-20[0-9][0-9]*Z) ;; *) log "$s: unexpected name; skipped"; continue;; esac
    [ -e "$A/$s" ] && { log "$s: already on gt but still on $h; NOT deleted (needs a look)"; continue; }
    if [ -n "${DRY:-}" ]; then echo "DRY $h: would archive $s"; continue; fi   # DRY=1: report only, no copy, no delete
    n=$(ssh -o BatchMode=yes -o ConnectTimeout=60 $h "find ~/contobs/standing/$s -type f | wc -l")
    [ "${n:-0}" -gt 0 ] || { log "$s: no files; skipped (left in place)"; continue; }
    ssh -o BatchMode=yes -o ConnectTimeout=60 $h "cd ~/contobs/standing && find $s -type f -print0 | sort -z | xargs -0 -r nice -n 19 ionice -c 3 sha256sum" > "$A/$s.sha256" \
      || { log "$s: manifest FAILED"; continue; }
    m=$(wc -l < "$A/$s.sha256")
    [ "$m" -eq "$n" ] || { log "$s: manifest $m lines vs $n files; skipped"; continue; }
    scp -q -r -o BatchMode=yes "$h:contobs/standing/$s" "$A/" || { log "$s: copy FAILED"; continue; }
    if (cd "$A" && sha256sum --quiet -c "$s.sha256" < /dev/null); then
      ssh -o BatchMode=yes -o ConnectTimeout=60 $h "rm -rf ~/contobs/standing/$s" && log "$s: $m files verified on gt, deleted on $h"
    else log "$s: VERIFY FAILED, kept on $h"; fi
  done
  log "$h disk after: $(ssh -o BatchMode=yes -o ConnectTimeout=60 $h 'df -h / | tail -1' | awk '{print $5}')"
done
