#!/usr/bin/env python3
"""Is the 1 Hz gating WWV's ticks or OUR OWN PPS? Toggle SDP0 and find out."""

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
import numpy as np, rspcap
from radiolock import radio
from wwvtick import coherent_demod, tone_power
SD="/home/bob/tools/sdpout.py"; RATE, SECS, OFFSET = 250e3, 120.0, 25e3
def sdp(p,c,on,hz=1):
    a=["sudo","python3",SD,"/dev/ptp0"]+(["perout","--pin",str(p),"--chan",str(c),"--freq",str(hz),"--align"] if on else ["off","--pin",str(p),"--chan",str(c)])
    subprocess.run(a,capture_output=True); time.sleep(1.2)
def gating(x, rate):
    a,_ = coherent_demod(x, rate, OFFSET, bw_hz=1200.0)
    tp = tone_power(a, rate, tone_hz=1000.0)
    k=int(rate//200); m=(tp.size//k)*k
    env=tp[:m].reshape(-1,k).mean(axis=1); env-=env.mean()
    E=np.abs(np.fft.rfft(env*np.hanning(env.size)))**2
    f=np.fft.rfftfreq(env.size,k/rate); med=np.median(E[(f>0.3)&(f<40)])
    return 10*np.log10(E[(f>0.95)&(f<1.05)].max()/med)
with radio("rsptoggle", what="PPS or WWV?", device="rspduo"), \
     radio("rsptoggle", what="PPS toggle (Bob authorised comb+PPS off for tick work)", device="comb"):
    r = rspcap.Rsp(devargs="driver=sdrplay,mode=ST", rate=RATE, freq=10e6-OFFSET,
                   bandwidth=200e3, antenna="Tuner 1 50 ohm", ifgr=40.0, rfgr=0.0, agc=False)
    sdp(1,1,False)                                   # comb off throughout
    for lab, pps in (("SDP0 ARMED   ", True), ("SDP0 DISARMED", False), ("SDP0 RE-ARMED", True)):
        sdp(0,0,pps)
        x, rep = r.capture(int(r.rate*SECS))
        if x is None or not rep.get("clean"):
            print(f"  {lab}: capture not clean", flush=True); continue
        print(f"  {lab}: 1 Hz gating of the 1 kHz band = {gating(x, r.rate):+6.1f} dB", flush=True)
    sdp(0,0,True); sdp(1,1,True,32000)
print("  SDP0 and SDP1 restored.", flush=True)
