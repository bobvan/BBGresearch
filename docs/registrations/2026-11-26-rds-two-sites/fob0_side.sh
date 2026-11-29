#!/bin/bash
# FoB0 side of the two-site RDS timetable (registration f96ca3b6 + AMENDMENT-1), on TimeHat rtl-BBG1. Pauses the one-day
# track, runs the same UTC timetable as fob1_rds_cap_v2.sh, then resumes the track until 19:00Z.
T0=1795696200; T1=1795703400; D=/exp/survey/rds_2site_fob0; mkdir -p $D
S=(90.1 91.5 94.3 101.1 101.9 104.3 104.7)
win() { case $1 in 90.1|91.5) echo "91.0 3.7";; 94.3) echo "95.0 19.7";; 101.1|101.9) echo "101.0 19.7";; 104.3|104.7) echo "105.0 19.7";; esac; }
# 1. stop the track cleanly, leaving at least 3 minutes before the first slot
while [ $(date +%s) -lt $(( T0 - 480 )) ]; do sleep 10; done
touch ../rds-track-20261125/STOP
while pgrep -f "[b]ash track.sh" >/dev/null; do sleep 5; done; echo "track stopped $(date -u +%T)Z"
ssh TimeHat 'python3 ~/bbg/dev/tools/radiolock.py --status 2>&1 | grep BBG1'
pull() { # slot dir tag
  rsync -a TimeHat:$1/rds_$2.u8 $D/$3.u8 && rsync -a TimeHat:$1/rds_$2.json $D/$3.json || { echo "PULL FAILED $3"; return; }
  a=$(ssh TimeHat "sha256sum $1/rds_$2.u8 | cut -c1-64"); b=$(sha256sum $D/$3.u8 | cut -c1-64)
  [ "$a" = "$b" ] && ssh TimeHat "rm -f -- $1/rds_$2.u8 $1/rds_$2.json; rmdir $1" && echo "ok $3 $(date -u +%T)Z" || echo "SHA MISMATCH $3"
}
i=0
while :; do
  ts=$(( T0 + 180*i )); [ $(( ts + 140 )) -gt $T1 ] && break
  now=$(date +%s); [ $now -gt $(( ts + 5 )) ] && { echo "slot $i skipped (late)"; i=$((i+1)); continue; }
  sleep $(( ts + 5 - now ))
  st=${S[$(( i % 7 ))]}; set -- $(win $st); fc=$1; g=$2; sd=/dev/shm/rds_2site/slot$(printf %03d $i); tag=slot$(printf %03d $i)_${st}_win$fc
  ssh -o ConnectTimeout=10 TimeHat "cd ~/survey_rds && PYTHONPATH=~/survey_rds:~/bbg/dev/tools python3 rdscap.py --serial BBG1 --out $sd --fc $fc --secs 130 --gain $g --who survey-rds-2site 2>/dev/null | grep MHz" || echo "CAPTURE FAILED slot $i"
  pull $sd $fc $tag &
  i=$((i+1))
done
wait; echo "TWOSITE-FOB0-DONE $(date -u +%FT%TZ)"
# 3. resume the track until 19:00Z (new tags 'd', so nothing of the first part is overwritten)
cd ../rds-track-20261125 && rm -f STOP && sed 's/c=$(printf %04d $cyc)/c=d$(printf %04d $cyc)/; s/t_end=$(( $(date +%s) + 26\*3600 ))/t_end=1795719600/; s/\[ $(( 10#$4 % 20 )) -eq 0 \]/[ $(( 10#${4#d} % 20 )) -eq 0 ]/' track.sh > track_b.sh && bash track_b.sh > track_b.log 2>&1
echo "TRACK-B-DONE $(date -u +%FT%TZ)"
