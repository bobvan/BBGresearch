#!/bin/sh
# wdlog.sh -- once a minute from cron (NOT a systemd timer: PID 1 is the thing being watched), one CSV row:
#   utc, uptime_s (/proc/uptime: CLOCK_BOOTTIME, = MONOTONIC on a Pi that never suspends), last_ping_mono_s, ping_age_s, hw_timeout_s
# After an unexplained reboot the last rows before it, and any gap between rows >= 60 s, show whether PID 1 went
# unkicked (Hardy, 2026-10-29).  systemd kicks at HALF the timeout, so ping_age up to ~150 s is normal at 5 min.
# ~60 B a row, ~86 kB a day.
out=${WDLOG:-$HOME/bbg-wdlog.csv}
[ -s "$out" ] || echo "utc,uptime_s,last_ping_mono_s,ping_age_s,hw_timeout_s" > "$out"
up=$(cut -d' ' -f1 /proc/uptime)
ping=$(systemctl show -p WatchdogLastPingTimestampMonotonic --value 2>/dev/null)
hw=$(cat /sys/class/watchdog/watchdog0/timeout 2>/dev/null)
awk -v t="$(date -u +%Y-%m-%dT%H:%M:%SZ)" -v up="$up" -v p="${ping:-}" -v hw="${hw:-}" \
  'BEGIN { ps = (p == "" ? "" : p / 1e6); age = (p == "" ? "" : sprintf("%.1f", up - p / 1e6)); printf "%s,%s,%s,%s,%s\n", t, up, ps, age, hw }' >> "$out"
