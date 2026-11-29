#!/bin/bash
D=/exp/survey/rds_epoch2
for fc in 89.0 91.0 93.0 95.0 97.0 99.0 101.0 103.0 105.0 107.0; do
  while [ $(pgrep -fc "[p]ython3 rdsct.py") -ge 3 ]; do sleep 10; done
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 nice -19 python3 rdsct.py $D/rds_$fc.u8 --json out_rds_$fc.json > log_rds_$fc.txt 2>&1 &
  sleep 2
done
wait; echo DECDONE $(date -u +%FT%TZ)
