#!/bin/bash
# RDS one-day track: capture on TimeHat (RAM), pull, verify, delete on host, decode two stations, thin raw. Stops on STOP or after 26 h.
D=/exp/survey/rds_track; O=out; mkdir -p $O; t_end=$(( $(date +%s) + 26*3600 )); cyc=0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
dec() { # fc stations tag
  nice -19 python3 rdsct.py $D/$3.u8 --stations $2 --json $O/$3.out.json > $O/$3.log 2>&1 && cp $D/$3.json $O/$3.side.json \
    && { [ $(( 10#$4 % 20 )) -eq 0 ] || rm -f -- $D/$3.u8; }
}
while [ ! -f STOP ] && [ $(date +%s) -lt $t_end ]; do
  c=$(printf %04d $cyc)
  for w in "91.0 3.7 90.1,91.5" "95.0 19.7 94.3" "101.0 19.7 101.1,101.9" "105.0 19.7 104.3,104.7"; do
    set -- $w; fc=$1; g=$2; st=$3; tag=c${c}_rds_$fc
    [ -f STOP ] && break
    mountpoint -q /exp || { echo "NO /exp"; exit 1; }
    ssh -o ConnectTimeout=15 TimeHat "cd ~/survey_rds && PYTHONPATH=~/survey_rds:~/bbg/dev/tools python3 rdscap.py --serial BBG1 --out /dev/shm/rds_trk --fc $fc --secs 130 --gain $g --who survey-rds 2>/dev/null | grep MHz" || { echo "CAPTURE FAILED $tag $(date -u +%T)"; sleep 60; continue; }
    rsync -a TimeHat:/dev/shm/rds_trk/rds_$fc.u8 $D/$tag.u8 && rsync -a TimeHat:/dev/shm/rds_trk/rds_$fc.json $D/$tag.json || { echo "PULL FAILED $tag"; sleep 60; continue; }
    a=$(ssh TimeHat "sha256sum /dev/shm/rds_trk/rds_$fc.u8 | cut -c1-64"); b=$(sha256sum $D/$tag.u8 | cut -c1-64)
    if [ "$a" = "$b" ]; then ssh TimeHat "rm -f -- /dev/shm/rds_trk/rds_$fc.u8 /dev/shm/rds_trk/rds_$fc.json"; echo "ok $tag $(date -u +%FT%TZ)"; else echo "SHA MISMATCH $tag"; continue; fi
    while [ $(pgrep -fc "[p]ython3 rdsct.py") -ge 2 ]; do sleep 5; done
    dec $fc $st $tag $c &
  done
  cyc=$((cyc+1))
done
wait; echo TRACKDONE $(date -u +%FT%TZ)
