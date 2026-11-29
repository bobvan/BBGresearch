#!/bin/bash
D=/exp/survey/psip_epoch2
for ch in $(seq 14 36); do
  j=$D/x310p_ch${ch}_fo3.json; [ -f $j ] || continue
  read fc t0 < <(python3 -I -c "import json;m=json.load(open('$j'));print(m['fc_realised'],repr(m['utc_sample0']))")
  echo "OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=/home/bob/git/BBGresearch-survey/tools nice -19 python3 psipstt.py $D/x310p_ch${ch}_fo3_full2s.ci16 --fs 10e6 --fc $fc --ch $ch --t0 $t0 --max-s 2.0 --json > out_ch${ch}.json 2> err_ch${ch}.txt"
done | xargs -P 2 -I{} bash -c "{}"
echo ALLDONE $(date -u +%FT%TZ)
