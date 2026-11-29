#!/bin/bash
# Decode every window; for 91.0 decode ONLY the registered re-capture (AMENDMENT-1).
D=~/survey_rds_data
for f in $D/run1/rds_*.u8 $D/run1_recap/rds_91.0.u8; do
  b=$(basename $f .u8)
  [ "$f" = "$D/run1/rds_91.0.u8" ] && continue
  echo "OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 nice -19 python3 rdsct.py $f --json out_$b.json > log_$b.txt 2>&1"
done | xargs -P 3 -I{} bash -c "{}"
echo ALLDONE
