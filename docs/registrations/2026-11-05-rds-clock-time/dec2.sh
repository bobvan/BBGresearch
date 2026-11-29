#!/bin/bash
# decode re-captures as they land; at most 3 at once
D=~/survey_rds_data/run2
for fc in 93.0 97.0 99.0 101.0 103.0 105.0 107.0; do
  until [ -f $D/rds_$fc.json ] && grep -q "verified+deleted $fc" recap2.log; do sleep 15; done
  while [ $(pgrep -fc "[p]ython3 rdsct.py") -ge 3 ]; do sleep 10; done
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 nice -19 python3 rdsct.py $D/rds_$fc.u8 --json out2_rds_$fc.json > log2_rds_$fc.txt 2>&1 &
  sleep 2
done
wait; echo DEC2DONE
