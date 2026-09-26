#!/usr/bin/env python3
"""The ticks are found; the 29/59 pattern is not. Look at the 60-second profile itself."""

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
import sys, time
sys.path.insert(0, "/home/bob/tools")
import numpy as np, rspcap
from radiolock import radio
from wwvtick import coherent_demod, tone_power, second_profile
RATE, SECS, OFFSET = 250e3, 180.0, 25e3
with radio("rspprofile", what="60-second tick profile", device="rspduo"):
    r = rspcap.Rsp(devargs="driver=sdrplay,mode=ST", rate=RATE, freq=10e6-OFFSET,
                   bandwidth=200e3, antenna="Tuner 1 50 ohm", ifgr=40.0, rfgr=0.0, agc=False)
    t0 = time.time()
    x, rep = r.capture(int(r.rate*SECS))
if x is None or not rep.get("clean"): sys.exit(f"  not clean: {rep}")
a, foff = coherent_demod(x, r.rate, OFFSET, bw_hz=1200.0)
tp = tone_power(a, r.rate, tone_hz=1000.0)
amp, phase, _ = second_profile(tp, r.rate, SECS)
sec0 = int(np.ceil(t0)) % 60
amp = np.roll(amp, -((60 - sec0) % 60))
n = (amp.size//60)*60
prof = amp[:n].reshape(-1,60)
med = np.median(prof, axis=0)
print(f"  {n//60} minutes, capture started at UTC second {sec0}, tick phase {phase*1000:.1f} ms")
print(f"  per-second tick amplitude, median across minutes (UTC second 0..59):")
for row in range(6):
    s = row*10
    print("   " + " ".join(f"{s+i:2d}:{med[s+i]:5.2f}" for i in range(10)))
c = np.median(med); mad = np.median(np.abs(med-c))*1.4826
z = (c-med)/(mad+1e-30)
lo = np.argsort(z)[-6:][::-1]
print(f"  median {c:.2f}  MAD-sigma {mad:.3f}")
print(f"  six LOWEST seconds: " + "  ".join(f"{i}(z={z[i]:+.1f})" for i in lo))
print(f"  WWV omits 29 and 59 -> z(29)={z[29]:+.1f}  z(59)={z[59]:+.1f}")
