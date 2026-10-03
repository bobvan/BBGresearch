#!/bin/bash
# Read-only temperature logger: DS3231 (on the HAT stack, nearest the i210 XO we have), Pi CPU, RP1.
# Started 2026-10-02 by the lead to correlate PHC servo adj with attic temperature. Touches no hardware state.
# flock makes a second start a no-op (the pgrep check self-matched through ssh -- see CLAUDE.md pgrep row).
exec 9>~/.thermlog.lock; flock -n 9 || exit 0
hw() { for h in /sys/class/hwmon/hwmon*; do [ "$(cat $h/name)" = "$1" ] && echo $h/temp1_input; done; }
D=$(hw ds3231); C=$(hw cpu_thermal); R=$(hw rp1_adc)
echo "# utc_iso,epoch,ds3231_mC,cpu_mC,rp1_mC" >> ~/thermlog.csv
while true; do echo "$(date -u +%Y-%m-%dT%H:%M:%SZ),$(date +%s),$(cat $D),$(cat $C),$(cat $R)" >> ~/thermlog.csv; sleep 10; done
