#!/bin/bash
# AMENDMENT-2 re-captures: one window at a time to TimeHat /dev/shm, pulled to gt, verified, deleted.
for fc in 93.0 97.0 99.0 101.0 103.0 105.0 107.0; do
  ssh TimeHat "cd ~/survey_rds && PYTHONPATH=~/survey_rds:~/bbg/dev/tools python3 rdscap.py --serial BBG1 --out /dev/shm/rds2 --fc $fc --secs 185 --gain 19.7 --who survey-rds 2>/dev/null | grep MHz"
  rsync -a /dev/null /dev/null
  rsync -a TimeHat:/dev/shm/rds2/rds_$fc.u8 TimeHat:/dev/shm/rds2/rds_$fc.json ~/survey_rds_data/run2/ || { echo "PULL FAILED $fc"; exit 1; }
  a=$(ssh TimeHat "sha256sum /dev/shm/rds2/rds_$fc.u8 | cut -c1-64"); b=$(sha256sum ~/survey_rds_data/run2/rds_$fc.u8 | cut -c1-64)
  [ "$a" = "$b" ] && ssh TimeHat "rm /dev/shm/rds2/rds_$fc.u8 /dev/shm/rds2/rds_$fc.json" && echo "verified+deleted $fc" || { echo "SHA MISMATCH $fc"; exit 1; }
done
echo RECAPDONE
