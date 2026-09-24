#!/usr/bin/env python3
"""Direct look: are there 32 kHz-spaced lines, comb ON vs OFF? No fold statistic."""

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
SD="/home/bob/tools/sdpout.py"; COMB=32000.0; RATE=2.048e6; ANT="Tuner 1 50 ohm"
def sdp1(on):
    a=["sudo","python3",SD,"/dev/ptp0"]+(["perout","--pin","1","--chan","1","--freq",str(int(COMB)),"--align"] if on else ["off","--pin","1","--chan","1"])
    subprocess.run(a,capture_output=True); time.sleep(1.2)
with radio("rspspec", what="direct comb spectrum", device="rspduo"), \
     radio("rspspec", what="comb toggle", device="comb"):
    r = rspcap.Rsp(devargs="driver=sdrplay,mode=ST", rate=RATE, freq=10e6-25e3,
                   bandwidth=200e3, antenna=ANT, ifgr=40.0, rfgr=0.0, agc=False)
    print(f"  {ANT}  {r.rate/1e6:.3f} MS/s  bw {r.bandwidth/1e3:.0f} kHz  ifgr {r.ifgr}", flush=True)
    n = int(r.rate*1.0)
    out = {}
    for lab, on in (("OFF1", False), ("ON  ", True), ("OFF2", False)):
        sdp1(on)
        x, rep = r.capture(n)
        if x is None or not rep.get("clean"):
            print(f"  {lab}: capture not clean {rep.get('overflows')} ovf", flush=True); continue
        X = np.abs(np.fft.fftshift(np.fft.fft(x*np.hanning(x.size))))**2
        f = np.fft.fftshift(np.fft.fftfreq(x.size, 1/r.rate))
        out[lab] = (X, f, float(np.max(np.abs(np.real(x)))))
        med = np.median(X)
        # power at multiples of COMB from the tune frequency, vs midpoints
        kk = np.arange(-30, 31)
        ong = [X[np.argmin(np.abs(f - k*COMB))] for k in kk if abs(k*COMB) < 0.45*r.rate]
        mid = [X[np.argmin(np.abs(f - (k+0.5)*COMB))] for k in kk if abs((k+0.5)*COMB) < 0.45*r.rate]
        print(f"  {lab}: adc_peak {out[lab][2]:.3f}  on-grid/mid median "
              f"{10*np.log10(np.median(ong)/np.median(mid)):+6.2f} dB   "
              f"strongest line {10*np.log10(X.max()/med):6.1f} dB at {f[np.argmax(X)]/1e3:+8.2f} kHz",
              flush=True)
    sdp1(True)
    if "ON  " in out and "OFF1" in out:
        Xon, f, _ = out["ON  "]; Xof, _, _ = out["OFF1"]
        d = Xon/np.maximum(Xof, 1e-30)
        top = np.argsort(d)[-8:][::-1]
        print("  bins that GREW most when the comb was armed (kHz from tune, ratio dB):", flush=True)
        print("   " + "  ".join(f"{f[i]/1e3:+.2f}:{10*np.log10(d[i]):.0f}" for i in top), flush=True)
