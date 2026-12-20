#!/bin/bash
# bbg-eth1watch: dates any movement of TimeHat's i226 (igc, eth1) error/timeout/reset counters (BBGresearch lead, 2026-12-20,
# on alpha's suggestion). Read-only: `ethtool -S` reads statistics registers and never resets the NIC. Writes ONLY on a change
# of a watched counter, of carrier_changes or of operstate, plus a full snapshot at start and hourly (~60 KB/day: well inside
# the SD write budget). Timestamps are REALTIME (the journal's clock), so a change lines up with the journal.
# Why: eth1 is NOT TimeHat's network (wlan0 holds the default route), so an igc wedge leaves the host reachable -- the trip
# wire is eth1's own state, and without a local record WHEN the counters moved would have to be reconstructed.
set -u
IF=eth1; LOG=${LOG:-/var/log/bbg/eth1-counters.log}; PERIOD=${PERIOD:-60}; FULL_EVERY=3600
WATCH=${WATCH:-'err|timeout|hang|reset|restart|drop|miss|skip|clear|fail|lost|abort'}   # LOG/PERIOD/WATCH overridable for the fire test only
mkdir -p "$(dirname "$LOG")"
snap() { /usr/sbin/ethtool -S "$IF" 2>&1 | sed -E 's/^ +//'; }
state() {
  local s; s=$(snap)
  printf '%s\n' "$s" | grep -E "^[a-z0-9_]*($WATCH)[a-z0-9_]*: " | sort
  echo "carrier_changes: $(cat /sys/class/net/$IF/carrier_changes 2>/dev/null || echo NA)"
  echo "operstate: $(cat /sys/class/net/$IF/operstate 2>/dev/null || echo NA)"
}
full() { { echo "$(date -u +%FT%TZ) FULL $1 boot_id $(cat /proc/sys/kernel/random/boot_id | cut -c1-13)"; snap | sed 's/^/  /';
           echo "  carrier_changes: $(cat /sys/class/net/$IF/carrier_changes 2>/dev/null)  operstate: $(cat /sys/class/net/$IF/operstate 2>/dev/null)"; } >> "$LOG"; }
full start; prev=$(state); last_full=$(date +%s)
while sleep "$PERIOD"; do
  cur=$(state)
  if [ "$cur" != "$prev" ]; then
    diff <(printf '%s\n' "$prev") <(printf '%s\n' "$cur") | grep -E '^[<>]' | tr '\n' ' ' | sed "s/^/$(date -u +%FT%TZ) CHANGE /; s/ *$/\n/" >> "$LOG"
    prev=$cur
  fi
  now=$(date +%s); if [ $((now - last_full)) -ge "$FULL_EVERY" ]; then full hourly; last_full=$now; fi
done
