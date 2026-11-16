#!/bin/bash
# wmcap_pull.sh HOST RUN_DIR DEST -- drain a wmcap run off the capture host while it runs (Caleb, 2026-11-16).
# Run it on the host that keeps the data (gt), NOT on the capture host: wmcap writes raw to tmpfs only and WAITS when its
# directory reaches its cap, so something must pull.  Finished files (*.npy, r*.json; never *.part) are copied and then
# removed from the capture host; run.json is copied each pass and left in place (wmcap rewrites it).  Stops when run.json
# says the run finished and nothing is left to pull.  Deletes nothing on the destination.
#   wmcap_pull.sh madhat /dev/shm/wmcap/20261116T030000Z ~/bbg-archive/calibration-paper-sources/wmcap-20261116
set -u
HOST=$1; SRC=$2; DEST=$3
case "$DEST" in /exp/*) mountpoint -q /exp || { echo "refusing: /exp is not mounted"; exit 1; };; esac
mkdir -p "$DEST" || exit 1
while true; do
  rsync -a --remove-source-files --include='*.npy' --include='b*.json' --exclude='*' -e "ssh -o BatchMode=yes" "$HOST:$SRC/" "$DEST/" || echo "  rsync failed at $(date -u +%T), retrying"
  rsync -a -e "ssh -o BatchMode=yes" "$HOST:$SRC/run.json" "$DEST/run.json" 2>/dev/null
  left=$(ssh -n -o BatchMode=yes "$HOST" "ls $SRC 2>/dev/null | grep -c -E '\.npy$|^b.*\.json$'")
  if grep -q '"finished_utc"' "$DEST/run.json" 2>/dev/null && [ "${left:-1}" = "0" ]; then
    echo "run finished and drained: $(ls "$DEST" | grep -c '\.npy$') raw files, $(du -sh "$DEST" | cut -f1) in $DEST"; exit 0
  fi
  sleep 5
done
