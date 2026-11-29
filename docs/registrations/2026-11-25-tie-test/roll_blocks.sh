#!/bin/bash
# Caleb, 2026-11-26: reduce the lead's hourly X310 RF 33 blocks to rows with Survey's fs_reduce.py UNCHANGED (hash checked at
# every pass).  One row file per capture under x310_rows_blocks/<block>/ ; never edits or moves the raw.  Stops after END.
R=/home/bob/git/BBGresearch-survey/NOTES/fieldsync-x310-20261125/fs_reduce.py; WANT=1185c3b0ab44ec11
SRC=/exp/lead/tie_x310; OUT=$(dirname "$0")/x310_rows_blocks; END=$(date -u -d "2026-11-30 13:00" +%s)
while [ "$(date -u +%s)" -lt "$END" ]; do
  h=$(sha256sum "$R" | cut -c1-16); if [ "$h" != "$WANT" ]; then echo "$(date -u +%FT%TZ) fs_reduce.py hash $h is not $WANT: STOPPED" >> "$OUT/roll.log"; exit 1; fi
  for c in "$SRC"/*/fs_rf33_*.ci16; do
    [ -e "$c" ] || continue; j="${c%.ci16}.json"; [ -e "$j" ] || continue
    b=$(basename "$(dirname "$c")"); o="$OUT/$b/$(basename "${c%.ci16}").row"; [ -s "$o" ] && continue
    [ $(( $(date +%s) - $(stat -c %Y "$j") )) -lt 20 ] && continue
    mkdir -p "$OUT/$b"
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 nice -19 python3 "$R" "$c" "$j" 33 > "$o.tmp" 2>> "$OUT/roll.err" && mv "$o.tmp" "$o" || { rm -f "$o.tmp"; echo "$(date -u +%FT%TZ) failed $c" >> "$OUT/roll.log"; }
  done
  sleep 60
done
echo "$(date -u +%FT%TZ) END reached" >> "$OUT/roll.log"
