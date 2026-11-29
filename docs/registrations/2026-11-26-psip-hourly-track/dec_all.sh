#!/bin/bash
# psipstt.py (add71a41, unchanged) on every channel of every pass; 3 at a time, low priority
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=/home/bob/git/BBGresearch-survey/tools
for p in /exp/survey/psip_track/2026*/; do pn=$(basename $p); mkdir -p out/$pn
  for j in $p/x310p_ch*_fo3.json; do ch=$(basename $j | sed 's/x310p_ch\([0-9]*\)_.*/\1/'); o=out/$pn/out_ch$ch.json; [ -s $o ] && continue
    read fc t0 < <(python3 -I -c "import json;m=json.load(open('$j'));print(m['fc_realised'],repr(m['utc_sample0']))")
    while [ $(jobs -r | wc -l) -ge 3 ]; do sleep 3; done
    ( nice -19 python3 psipstt.py ${j%.json}_full2s.ci16 --fs 10e6 --fc $fc --ch $ch --t0 $t0 --max-s 2.0 --json > $o.tmp 2> out/$pn/err_ch$ch.txt && mv $o.tmp $o ) &
  done
done; wait; echo DECDONE $(date -u +%FT%TZ)
