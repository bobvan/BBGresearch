#!/bin/bash
# epoch 2: one window at a time to TimeHat /dev/shm, pulled to gt, verified, deleted (the 11-06 recap2.sh, all ten windows)
D=/exp/survey/rds_epoch2
for fc in 89.0 91.0 93.0 95.0 97.0 99.0 101.0 103.0 105.0 107.0; do
  ssh TimeHat "cd ~/survey_rds && PYTHONPATH=~/survey_rds:~/bbg/dev/tools python3 rdscap.py --serial BBG1 --out /dev/shm/rds_e2 --fc $fc --secs 185 --gain 19.7 --who survey-rds 2>/dev/null | grep MHz"
  rsync -a TimeHat:/dev/shm/rds_e2/rds_$fc.u8 TimeHat:/dev/shm/rds_e2/rds_$fc.json $D/ || { echo "PULL FAILED $fc"; exit 1; }
  a=$(ssh TimeHat "sha256sum /dev/shm/rds_e2/rds_$fc.u8 | cut -c1-64"); b=$(sha256sum $D/rds_$fc.u8 | cut -c1-64)
  [ "$a" = "$b" ] && ssh TimeHat "rm -f -- /dev/shm/rds_e2/rds_$fc.u8 /dev/shm/rds_e2/rds_$fc.json" && echo "verified+deleted $fc $(date -u +%T)Z" || { echo "SHA MISMATCH $fc"; exit 1; }
done
echo CAPDONE $(date -u +%FT%TZ)
