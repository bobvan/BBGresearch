#!/bin/bash
# seqrun.sh FREE_SECONDS STEER_SECONDS -- TimeHat test sequence with DYNAMIC baselines (Bob 2026-12-11):
#   baseline (until settled AND observations flowing) -> FREE RUN -> baseline (until settled) -> KF-STEERED -> baseline
# "Settled" is evidence, not a fixed wait: over the last 300 s of the GNSS servo's journal, at least 280 samples, every
# |phase| <= 100 ns, |mean phase| <= 30 ns, and the servo's frequency output spanning <= 10 ppb (measured normal: 5.3).  Each baseline is at least
# 300 s by construction and gives up after 45 min (ABORT, GNSS servo left running).  Never steps, never touches pins.
# Run detached as root.  Log: ~/holdtest/seq_<start>.log (every phase boundary, exact times).
set -u
FREE=${1:?free-run seconds}; STEER=${2:?steered seconds}
D=/home/bob/holdtest; T0=$(date -u +%Y%m%dT%H%MZ); J="$D/seq_$T0.log"
SER=/dev/serial/by-id/usb-u-blox_AG_-_www.u-blox.com_u-blox_GNSS_receiver-if00
UNIT_ARGS=(/usr/bin/python3 -u /home/bob/bbg/prod/tools/tm2servo.py /dev/ptp0 "$SER" run 172800)
say() { echo "$(date -u +%FT%T.%3NZ) $*" >> "$J"; }
stats() {  # prints: n maxabs mean fspan fmean   over the last 300 s
  journalctl -u bbg-tm2servo --since "-300s" --no-pager -o cat | awk '$1 ~ /^[0-9]+$/ && NF>=3 && $3 ~ /^[-+][0-9.]+$/ {
    p=$2; a=p<0?-p:p; if (a>m) m=a; s+=p; f=$3+0; fs+=f; if (n==0||f<lo) lo=f; if (n==0||f>hi) hi=f; n++}
    END {if (n) printf "%d %d %.1f %.2f %.3f\n", n, m, s/n, hi-lo, fs/n; else print "0 0 0 0 0"}'
}
settle() {  # $1 = label; $2 = also require obs.csv fresh (1/0).  Sets F0.  Returns 1 on timeout.
  local t_end=$(( $(date +%s) + ${3:-2700} )) last=0
  while [ "$(date +%s)" -lt "$t_end" ]; do
    read -r n m mean span fmean <<< "$(stats)"
    local age=$(( $(date +%s) - $(stat -c %Y "$D/obs.csv" 2>/dev/null || echo 0) ))
    local ok=1; [ "$n" -ge 280 ] && [ "$m" -le 100 ] || ok=0
    awk -v a="$mean" -v b="$span" 'BEGIN {exit !((a<0?-a:a) <= 30 && b <= 10)}' || ok=0
    [ "$2" = 1 ] && [ "$age" -gt 300 ] && ok=0
    if [ $(( $(date +%s) - last )) -ge 60 ] || [ $ok = 1 ]; then
      say "$1: n $n, max|phase| $m ns, mean $mean ns, freq span $span ppb, obs age ${age} s -> $([ $ok = 1 ] && echo SETTLED || echo waiting)"; last=$(date +%s); fi
    [ $ok = 1 ] && { F0=$fmean; return 0; }
    sleep 10
  done
  say "$1: NOT settled in time: ABORT, GNSS servo left running"; return 1
}
servo_start() { systemd-run --unit=bbg-tm2servo --uid=bob -p Restart=no "${UNIT_ARGS[@]}" >> "$J" 2>&1; say "GNSS servo restarted: $(systemctl is-active bbg-tm2servo)"; }
phase() { echo "$1 $(date +%s) $(date -u +%FT%TZ)" > "$D/phase.txt.tmp" && mv "$D/phase.txt.tmp" "$D/phase.txt"; chown bob: "$D/phase.txt"; }
pins() { cat /sys/class/ptp/ptp0/pins/* | tr '\n' ';'; }

say "sequence start: free ${FREE}s, steer ${STEER}s; pins $(pins)"; phase baseline
settle "BASELINE 1" 1 7200 || exit 1   # the first baseline also waits for the calibration (obs.csv), up to 2 h
TAG=$(date -u +%Y%m%dT%H%MZ)
systemctl stop bbg-tm2servo; phase freerun; say "PHASE free-run START (hold $F0 ppb) -> $D/hold_$TAG.csv"
( sleep 20; DRY=1 python3 -u /home/bob/remotekf.py /dev/ptp0 /dev/null "$D/obs.csv" /dev/null $((FREE - 40)) > "$D/kfdry_$TAG.log" 2>&1 ) &
python3 -u /home/bob/holdtest.py /dev/ptp0 "$SER" "$F0" "$FREE" "$D/hold_$TAG.csv" >> "$J" 2>&1
say "PHASE free-run END rc=$?; pins $(pins)"; servo_start; phase baseline
settle "BASELINE 2" 1 || exit 1
TAG=$(date -u +%Y%m%dT%H%MZ)
systemctl stop bbg-tm2servo; phase steered; say "PHASE kf-steered START (rate $F0 ppb) -> $D/kf_truth_$TAG.csv, $D/kf_$TAG.log"
F0=$F0 python3 -u /home/bob/remotekf.py /dev/ptp0 "$SER" "$D/obs.csv" "$D/kf_truth_$TAG.csv" "$STEER" > "$D/kf_$TAG.log" 2>&1
say "PHASE kf-steered END rc=$?; pins $(pins)"; servo_start; phase baseline
settle "BASELINE 3" 0; say "sequence END"
chown bob: "$D"/*
