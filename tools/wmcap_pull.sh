#!/bin/bash
# wmcap_pull.sh HOST RUN_DIR DEST -- drain a wmcap run off the capture host while it runs (Caleb, 2026-11-16).
# Run it on the host that keeps the data (gt), NOT on the capture host: wmcap writes raw to tmpfs only and WAITS when its
# directory reaches its cap, so something must pull.  Each pass: list the finished files on the host (*.npy, b*.json; a
# file still being written is *.part and is never listed), take their sha256 ON THE HOST, copy them, verify the sha256
# HERE, and only then remove exactly those files from the host (the lead's review: removal on a checksum we made, not on
# rsync's own).  run.json is copied each pass and left in place.  The checksums accumulate in DEST/SHA256SUMS.
# The host-side checksum and rsync run at nice 19: on 2026-11-16 a 12.5 MS/s sweep plus a 1.1 GB pull with sha256 loaded MadHat
# enough (load 9.3) to starve its own receive loop and back up bbgld's writer for a minute (the lead).
# Stops when run.json says the run finished and nothing is left.  Deletes nothing on the destination.
#   wmcap_pull.sh madhat /dev/shm/wmcap/20261116T030000Z ~/bbg-archive/calibration-paper-sources/wmcap-20261116
set -u
HOST=$1; SRC=$2; DEST=$3; SSH="ssh -n -o BatchMode=yes"
case "$DEST" in /exp/*) mountpoint -q /exp || { echo "refusing: /exp is not mounted"; exit 1; };; esac
mkdir -p "$DEST" || exit 1
while true; do
  list=$($SSH "$HOST" "cd '$SRC' 2>/dev/null && ls | grep -E '\\.npy\$|^b.*\\.json\$'" | tr '\n' ' ')
  if [ -n "$list" ]; then
    if $SSH "$HOST" "cd '$SRC' && nice -n 19 sha256sum -- $list" > "$DEST/.pull.sha" && [ -s "$DEST/.pull.sha" ] \
       && printf '%s\n' $list | rsync -a --files-from=- --rsync-path="nice -n 19 rsync" -e "ssh -o BatchMode=yes" "$HOST:$SRC/" "$DEST/" \
       && (cd "$DEST" && sha256sum -c --quiet .pull.sha); then
      $SSH "$HOST" "cd '$SRC' && rm -f -- $list" && cat "$DEST/.pull.sha" >> "$DEST/SHA256SUMS"
    else
      echo "  pass failed at $(date -u +%T) (copy or checksum); nothing removed from $HOST, retrying"
    fi
  fi
  rsync -a -e "ssh -o BatchMode=yes" "$HOST:$SRC/run.json" "$DEST/run.json" 2>/dev/null
  left=$($SSH "$HOST" "ls '$SRC' 2>/dev/null | grep -c -E '\\.npy\$|^b.*\\.json\$'")
  if grep -q '"finished_utc"' "$DEST/run.json" 2>/dev/null && [ "${left:-1}" = "0" ]; then
    echo "run finished and drained: $(ls "$DEST" | grep -c '\.npy$') raw files, $(du -sh "$DEST" | cut -f1) in $DEST"; exit 0
  fi
  sleep 5
done
