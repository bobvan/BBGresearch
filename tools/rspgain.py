#!/usr/bin/env python3
"""Gain sweep on the port that has signal. ifgr is a REDUCTION: larger = less gain."""

# ---- SAFETY GUARD, added 2026-09-24 ------------------------------------------
# This script has no argument parser and ACTS ON HARDWARE as soon as it is run.
# MEASURED COST: on 2026-09-24 a `--help` on rspgain.py started a real gain sweep,
# took the rspduo and comb locks, toggled SDP1, and -- killed part-way by a pipe --
# left the comb DISARMED on a bench that had just been handed over with it armed
# and verified.  `--help` is the commonest way anyone probes an unfamiliar tool, so
# it must not be the way they change the bench.
#
# This intercepts -h/--help BEFORE any hardware work.  A normal invocation is
# unchanged.
import sys as _sys
if any(_a in ("-h", "--help") for _a in _sys.argv[1:]):
    print(__doc__ or "(no docstring)")
    print("\n  ** NO ARGUMENT PARSER: any invocation other than -h/--help ACTS ON")
    print("     HARDWARE immediately -- it takes locks and may toggle the comb.")
    print("     Read the source before running it.")
    raise SystemExit(0)
# -----------------------------------------------------------------------------
import sys, time, subprocess
sys.path.insert(0, "/home/bob/tools")
import numpy as np, rspcap, require_signals as rs
from radiolock import radio
SD="/home/bob/tools/sdpout.py"; COMB=32000.0; RATE=2.048e6; ANT="Tuner 1 50 ohm"
def sdp1(on):
    a=["sudo","python3",SD,"/dev/ptp0"]+(["perout","--pin","1","--chan","1","--freq",str(int(COMB)),"--align"] if on else ["off","--pin","1","--chan","1"])
    subprocess.run(a,capture_output=True); time.sleep(1.0)
print(f"  {ANT}, {RATE/1e6:.3f} MS/s, comb {COMB/1000:.0f} kHz")
print(f"  {'ifgr':>5} {'adc_peak':>9} {'rail%':>7} {'OFF1':>7} {'ON':>7} {'OFF2':>7} {'delta':>7}")
with radio("rspgain", what="gain sweep for the comb", device="rspduo"), \
     radio("rspgain", what="comb toggle", device="comb"):
    for ifgr in (20, 30, 40, 50, 59):
        try:
            r = rspcap.Rsp(devargs="driver=sdrplay,mode=ST", rate=RATE, freq=10e6-25e3,
                           bandwidth=200e3, antenna=ANT, ifgr=float(ifgr), rfgr=0.0, agc=False)
        except Exception as e:
            print(f"  {ifgr:5d}  open failed: {str(e)[:50]}", flush=True); continue
        n = int(r.rate*0.5)
        def one():
            x, rep = r.capture(n)
            if x is None or not rep.get("clean"): return float("nan"), float("nan"), float("nan")
            re_ = np.real(x)
            return (rs.comb_grid_db(x, r.rate, COMB), float(np.max(np.abs(re_))),
                    float(np.mean(np.abs(re_) >= 0.999))*100)
        sdp1(False); o1,pk,rail = one()
        sdp1(True);  on,pk2,rail2 = one()
        sdp1(False); o2,_,_ = one()
        print(f"  {ifgr:5d} {pk2:9.3f} {rail2:6.2f}% {o1:7.2f} {on:7.2f} {o2:7.2f} "
              f"{on-(o1+o2)/2:+7.2f}", flush=True)
        del r
    sdp1(True)
print("  comb left ARMED.", flush=True)
