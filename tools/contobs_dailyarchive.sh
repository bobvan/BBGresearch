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
#   * refuses to start if /exp has < 20 GB free; one host's failure never stops the other.
# Log: /exp/lead/contobs_archive/<host>/standing/rotate.log (one line per action, UTC).  DRY=1 prints what it would archive and touches nothing.
set -u
PATH=/usr/local/bin:/usr/bin:/bin
MINFREE_GB=20
ROOT=${CONTOBS_ARCHIVE_ROOT:-/exp/lead/contobs_archive}
mountpoint -q /exp || { echo "$(date -u +%FT%TZ) /exp is not mounted (gt off Deca?): nothing archived" >&2; exit 1; }
[ -d "$ROOT" ] && [ -w "$ROOT" ] || { echo "$(date -u +%FT%TZ) $ROOT missing or not writable: nothing archived" >&2; exit 1; }
declare -A PREFIX=([madhat]=MadHat [newhat]=NewHat)
free_gb=$(df -BG --output=avail "$ROOT" | tail -1 | tr -dc 0-9)
for h in madhat newhat; do
  A=$ROOT/$h/standing; mkdir -p "$A"; L=$A/rotate.log
  log(){ echo "$(date -u +%FT%TZ) [daily] $*" >> "$L"; }
  [ "${free_gb:-0}" -ge $MINFREE_GB ] || { log "$ROOT has ${free_gb} GB free (< $MINFREE_GB): nothing archived"; continue; }
  P=${PREFIX[$h]}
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
    ssh -o BatchMode=yes -o ConnectTimeout=60 $h "cd ~/contobs/standing && find $s -type f -print0 | sort -z | xargs -0 -r sha256sum" > "$A/$s.sha256" \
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
