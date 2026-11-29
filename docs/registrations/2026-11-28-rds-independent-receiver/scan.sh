#!/bin/bash
# one pass over the stations on the radio: tune, log SEC seconds each. usage: scan.sh SEC f1 f2 ...
SEC=$1; shift
for f in "$@"; do k=$(python3 -c "print(int(round($f*1000)))"); ssh -o ConnectTimeout=8 clkPoc3 "python3 /tmp/xdr_log.py --port /dev/ttyUSB0 --label $f --out /tmp/rds-radio --seconds $SEC --tune-khz $k" 2>&1 | cut -c1-120; done; echo SCANDONE $(date -u +%T)
