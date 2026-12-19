#!/bin/bash
# sd_archive_host.sh -- run ON gt.  Usage: tools/sd_archive_host.sh <host> <last spool day YYYYMMDD>   (DRY=1 to size only).  Archive old bbgld records from a lab host's SD card to /exp, verify, then free them.
# Bob, 2026-12-19: "Do something to clean up /home and lab hosts as needed."  The lead, 2026-12-19.  First run: MadHat, days
# 20261005..20261216 + 329 closed logs, all verified, card 80 % -> 50 % (/exp/lead/bbgld-archive/madhat-20261219/archive.log).
#   1. complete spool days (<= LAST_DAY), each as ONE tar on /exp; the tar stream is hashed on the host IN THE PIPE (no SD
#      write) and the received tar is hashed on gt; the member count is checked against the host's own file count;
#   2. named loose files (kept .cs16 raw that bbgld's kept-raw cap does not match; dated logs older than MIN_AGE_D and not
#      open by any process): copied by tar, then sha256 per file on BOTH sides compared;
#   3. ONLY after every verification passes: unlink on the host, one day per pass with a pause (the SD stall rule:
#      docs/design/sd-write-budget.md), at idle I/O priority.  Nothing that failed verification is touched.
# DRY=1: list and size only.  Never a glob on a variable: every unlink comes from a verified manifest of literal names.
set -u -o pipefail
H=${1:?host}; LAST_DAY=${2:?last spool day to archive, YYYYMMDD}; MIN_AGE_D=${MIN_AGE_D:-3}
DEST=/exp/lead/bbgld-archive/${H,,}-$(date -u +%Y%m%d)
mountpoint -q /exp || { echo "/exp not mounted: nothing done" >&2; exit 1; }
mkdir -p "$DEST" || exit 1
LOG=$DEST/archive.log; log(){ echo "$(date -u +%FT%TZ) $*" | tee -a "$LOG"; }
R="sudo -n nice -n 19 ionice -c3"
# --- the day list and the loose-file manifest, from the host's own view
DAYS=$(ssh -o BatchMode=yes "$H" "cd /var/lib/bbgld/spool && ls -d 2026[0-9][0-9][0-9][0-9] 2>/dev/null" | awk -v l="$LAST_DAY" '$1<=l')
OPEN=$(ssh -o BatchMode=yes "$H" 'sudo -n find /proc/[0-9]*/fd -lname "/var/lib/bbgld/*" -printf "%l\n" 2>/dev/null | sort -u')
LOOSE=$(ssh -o BatchMode=yes "$H" "cd /var/lib/bbgld && sudo -n find . -maxdepth 1 -type f -mtime +$MIN_AGE_D \\( -name 'tm2raw-2026*' -o -name 'extint-2026*' -o -name 'shadowkf-2026*' -o -name 'shadowkf-upd-2026*' -o -name 'gnss-shadow-2026*' -o -name 'latency-2026*' -o -name 'pn511-fields-2026*' \\) -printf '%P\n'; sudo -n find spool -maxdepth 2 -type f -name '*.cs16' -mtime +0 -printf '%p\n'" | sort)
# never a file a process holds open
LOOSE=$(comm -23 <(echo "$LOOSE" | sed '/^$/d' | sort) <(echo "$OPEN" | sed 's|^/var/lib/bbgld/||' | sort))
# a .cs16 inside a day we archive whole is carried by that day's tar: drop it from the loose list
for d in $DAYS; do LOOSE=$(echo "$LOOSE" | grep -v "^spool/$d/" || true); done
log "host $H: days $(echo $DAYS | wc -w) ($(echo $DAYS | awk '{print $1}')..$(echo $DAYS | awk '{print $NF}')), loose files $(echo "$LOOSE" | sed '/^$/d' | wc -l), open files excluded $(echo "$OPEN" | sed '/^$/d' | wc -l)"
if [ -n "${DRY:-}" ]; then
  ssh -o BatchMode=yes "$H" "cd /var/lib/bbgld/spool && sudo -n du -cs --block-size=1M $(echo $DAYS)" | tail -1 | sed 's/^/days MB: /'
  echo "$LOOSE" | sed '/^$/d' | ssh -o BatchMode=yes "$H" 'cd /var/lib/bbgld && sudo -n xargs -d "\n" du -c --block-size=1M' | tail -1 | sed 's/^/loose MB: /'
  echo "$LOOSE" | sed '/^$/d' | head -5; exit 0
fi
OKDAYS=""
for d in $DAYS; do
  n_host=$(ssh -o BatchMode=yes "$H" "sudo -n find /var/lib/bbgld/spool/$d -type f | wc -l")
  h_host=$(ssh -o BatchMode=yes "$H" "cd /var/lib/bbgld/spool && $R tar -cf - $d | tee >(sha256sum >&2) >/dev/null" 2>&1 >/dev/null | awk '{print $1}')
  ssh -o BatchMode=yes "$H" "cd /var/lib/bbgld/spool && $R tar -cf - $d" > "$DEST/spool-$d.tar" </dev/null
  h_gt=$(sha256sum < "$DEST/spool-$d.tar" | awk '{print $1}'); n_gt=$(tar -tf "$DEST/spool-$d.tar" | grep -vc '/$')
  if [ -n "$h_host" ] && [ "$h_host" = "$h_gt" ] && [ "$n_host" = "$n_gt" ] && [ "$n_gt" -gt 0 ]; then
    echo "$h_gt  spool-$d.tar" >> "$DEST/SHA256SUMS"; OKDAYS="$OKDAYS $d"; log "day $d: $n_gt files, tar sha256 ${h_gt:0:16} matches host"
  else
    log "day $d: VERIFY FAILED (host $n_host files ${h_host:0:16}, gt $n_gt files ${h_gt:0:16}): left on the host"; rm -f "$DEST/spool-$d.tar"
  fi
  # NB: the two tar runs read the same unchanged day (complete days only), so the streams are identical; tar is deterministic
  # for the same tree and the same GNU tar
done
OKLOOSE=""
if [ -n "$(echo "$LOOSE" | sed '/^$/d')" ]; then
  echo "$LOOSE" | sed '/^$/d' > "$DEST/loose.manifest"
  ssh -o BatchMode=yes "$H" "cd /var/lib/bbgld && $R tar -cf - -T -" < "$DEST/loose.manifest" | tar -xf - -C "$DEST"
  ssh -o BatchMode=yes "$H" "cd /var/lib/bbgld && $R xargs -d '\n' sha256sum" < "$DEST/loose.manifest" > "$DEST/loose.host.sha256"
  ( cd "$DEST" && sha256sum -c loose.host.sha256 < /dev/null ) > "$DEST/loose.check" 2>&1
  OKLOOSE=$(grep -E ': OK$' "$DEST/loose.check" | sed 's/: OK$//')
  log "loose: $(echo "$OKLOOSE" | sed '/^$/d' | wc -l) of $(wc -l < "$DEST/loose.manifest") verified"
fi
# --- free on the host: verified items only, one day per pass, paced
for d in $OKDAYS; do
  ssh -o BatchMode=yes "$H" "cd /var/lib/bbgld/spool || exit 1; [ -d '$d' ] && $R rm -r -- '$d'" && log "freed day $d" || log "free day $d FAILED"
  sleep 20
done
if [ -n "$(echo "$OKLOOSE" | sed '/^$/d')" ]; then
  echo "$OKLOOSE" | sed '/^$/d' | ssh -o BatchMode=yes "$H" "cd /var/lib/bbgld || exit 1; $R xargs -d '\n' rm --" && log "freed $(echo "$OKLOOSE" | sed '/^$/d' | wc -l) loose files"
fi
ssh -o BatchMode=yes "$H" 'df -h / | tail -1' | sed 's/^/host disk after: /' | tee -a "$LOG"
