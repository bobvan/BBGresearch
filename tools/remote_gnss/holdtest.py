#!/usr/bin/env python3
"""holdtest.py PTPDEV SERIAL HOLD_PPB SECONDS LOGCSV -- open-loop HOLDOVER of a PHC, with GNSS measured and NOT applied
(CALIBRATING mode; Bob, 2026-12-10, TimeHat at FiL1).  Run only after the steering servo has been STOPPED.

1. sets the PHC's frequency to HOLD_PPB once (the servo's integral, chosen by the caller) -- NO step, NO pin change, so the
   PEROUTs keep running and the comb epoch only drifts with the PHC;
2. for SECONDS logs every UBX-TIM-TM2 edge of the PHC's own PPS as TRUTH: utc_edge, phase_ns (PHC edge minus GNSS,
   tm2servo's sign), accEst_ns, ok, flags, adjfine read back each second (it must not move);
3. exits.  The caller restarts the servo, which resumes by FREQUENCY only (tm2servo run never steps).
CSV: unix_time_of_read, phase_ns, accEst_ns, ok, flags, valid, adjfine_ppb_readback"""
import os, sys, time
sys.path.insert(0, "/home/bob/bbg/prod/tools")   # absolute: run as root, ~ is /root (rehearsal 12-10 19:21Z)
from tm2servo import Phc, open_raw, tm2_stream

dev, ser, hold, secs, out = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
phc = Phc(dev); fd = open_raw(ser)
before = phc.get_freq_ppb()
phc.set_freq_ppb(hold)
after = phc.get_freq_ppb()
t0 = time.time()
with open(out, "a") as f:
    f.write(f"# HOLD START {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(t0))} adjfine before {before:+.3f} set {hold:+.3f} "
            f"readback {after:+.3f} ppb; {secs:.0f} s\n"); f.flush()
    print(f"HOLD START {time.strftime('%H:%M:%SZ', time.gmtime(t0))}: adjfine {before:+.1f} -> {after:+.1f} ppb", flush=True)
    n = 0
    for ph, acc, ok, fl, tb, v, *_ in tm2_stream(fd, secs):
        rb = phc.get_freq_ppb()
        f.write(f"{time.time():.3f},{ph},{acc},{int(ok)},{fl},{int(v)},{rb:.3f}\n"); f.flush(); n += 1
        if n % 60 == 0: print(f"  {n:6d} s  phase {ph:+12d} ns  accEst {acc}  adjfine {rb:+.1f}", flush=True)
    f.write(f"# HOLD END {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} after {n} edges\n")
print(f"HOLD END {time.strftime('%H:%M:%SZ', time.gmtime())}: {n} edges logged", flush=True)
