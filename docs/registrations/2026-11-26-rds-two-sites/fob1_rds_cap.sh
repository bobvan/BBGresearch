#!/bin/bash
# FoB1 RDS clock time, single-station captures on a UTC timetable (Survey for the lead, 2026-11-25). Run ON NewHat.
# usage: fob1_rds_cap.sh <serial> <gain_db> <t0_unix> <t1_unix> <outdir under /dev/shm>
# Slot i (180 s long, from t0) takes station S[i mod 7]: capture starts at slot start + 5 s and lasts 130 s, ONE open per
# capture (rdscap.py opens, captures, closes), so at least 45 s pass between a close and the next open. 240 kS/s.
# Stops if MemAvailable < 400 MB, if STOP exists in the outdir, or at t1. Writes only under <outdir>. The puller removes files.
set -u; SER=$1; G=$2; T0=$3; T1=$4; OUT=$5; S=(90.1 91.5 94.3 101.1 101.9 104.3 104.7)
case "$OUT" in /dev/shm/*) ;; *) echo "outdir must be under /dev/shm"; exit 2;; esac
mkdir -p "$OUT"; chronyc tracking > "$OUT/chrony_start.txt" 2>&1
i=0
while :; do
  ts=$(( T0 + 180*i )); [ $(( ts + 140 )) -gt "$T1" ] && break
  now=$(date +%s); [ "$now" -gt $(( ts + 5 )) ] && { i=$((i+1)); continue; }          # slot already begun: skip it, never start late
  [ -f "$OUT/STOP" ] && { echo "STOP file"; break; }
  sleep $(( ts + 5 - now ))
  ma=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); [ "$ma" -lt 400 ] && { echo "MemAvailable $ma MB < 400: stopping"; break; }
  st=${S[$(( i % 7 ))]}; d="$OUT/slot$(printf %03d $i)_$st"; mkdir -p "$d"
  python3 rdscap.py --serial "$SER" --out "$d" --fc "$st" --secs 130 --gain "$G" --rate 240000 --who survey-rds-fob1 2>"$d/stderr.txt" | grep MHz
  chronyc tracking > "$d/chrony.txt" 2>&1; echo "slot $i $st done $(date -u +%FT%TZ) MemAvailable ${ma} MB" | tee -a "$OUT/cap.log"
  i=$((i+1))
done
chronyc tracking > "$OUT/chrony_end.txt" 2>&1; echo CAPDONE
