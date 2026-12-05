#!/usr/bin/env python3
"""LonSky boot, step 2: wait for the servo to LOCK, then establish the pins once, with the guard, and log what was set.
The lead, 2026-12-05.  Lock = the last 20 logged samples within +-200 ns and none marked LOST.  Never re-arms later:
a deployed node DETECTS loss (bbg-watermark-check, read-only) and never silently repairs it (RULE 2)."""
import glob, os, sys, time
NAME = os.environ.get("BBG_CLOCK_NAME", "98b78523d913"); LOG = "/home/bob/extts_servo.csv"
sys.path.insert(0, "/home/bob/bbg/prod/tools"); sys.path.insert(0, "/home/bob/bbg/prod/src/bbg")
def find():
    for p in sorted(glob.glob("/sys/class/ptp/ptp*")):
        try:
            if open(p + "/clock_name").read().strip() == NAME: return "/dev/" + os.path.basename(p)
        except OSError: pass
t0 = time.time(); start_size = os.path.getsize(LOG) if os.path.exists(LOG) else 0
while True:
    if time.time() - t0 > 1800: sys.exit("bbg establish: the servo did not lock in 30 min; pins NOT armed")
    time.sleep(5)
    try:
        with open(LOG) as f:
            f.seek(start_size); rows = [l.strip().split(",") for l in f if l.strip()]
    except OSError: continue
    last = rows[-20:]
    if len(last) == 20 and all(r[3] != "LOST" and abs(int(r[2])) <= 200 for r in last): break
dev = find()
if not dev: sys.exit(f"bbg establish: PHC {NAME} gone; pins NOT armed")
from phcguard import require_output_allowed
require_output_allowed(dev, [0, 3], tool="bbg-establish")           # refuses SDP1/SDP2 on this card by its marker
import require_signals as r
got = r.establish(dev, comb_hz=32000.0, pps_hz=1.0, comb_pin=(3, 1), pps_pin=(0, 0))
print(f"bbg establish: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} {dev} {got.get('established')} pins {got.get('pins_readback')}", flush=True)
