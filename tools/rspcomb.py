#!/usr/bin/env python3
"""Find the injector on the RSPduo's ports and take Caleb's comb-level anchor."""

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
import numpy as np, SoapySDR, rspcap, require_signals as rs
from radiolock import radio
SD = "/home/bob/tools/sdpout.py"
COMB = 32000.0

def sdp1(on):
    a = ["sudo","python3",SD,"/dev/ptp0"] + (["perout","--pin","1","--chan","1",
         "--freq",str(int(COMB)),"--align"] if on else ["off","--pin","1","--chan","1"])
    subprocess.run(a, capture_output=True); time.sleep(1.0)

d0 = SoapySDR.Device("driver=sdrplay,mode=ST")
rates = sorted(float(r) for r in d0.listSampleRates(SoapySDR.SOAPY_SDR_RX, 0))
ants  = list(d0.listAntennas(SoapySDR.SOAPY_SDR_RX, 0))
del d0
ok = [r for r in rates if abs(r/COMB - round(r/COMB)) < 1e-9 and 1.5e6 <= r <= 9e6]
print(f"  antennas: {ants}")
print(f"  rates {rates[0]/1e6:.3f}-{rates[-1]/1e6:.3f} MS/s; usable for a {COMB/1000:.0f} kHz fold: "
      f"{[f'{r/1e6:.3f}' for r in ok[:6]]}", flush=True)
if not ok:
    sys.exit("  no sample rate divides the comb spacing exactly -- comb_grid_db needs one")
rate = ok[0]

with radio("rspcomb", what="find the injector port, anchor the comb level", device="rspduo"), \
     radio("rspcomb", what="comb toggle", device="comb"):
    for ant in ants:
        try:
            r = rspcap.Rsp(devargs="driver=sdrplay,mode=ST", rate=rate, freq=10e6 - 25e3,
                           bandwidth=200e3, antenna=ant, ifgr=float(__import__("os").environ.get("IFGR","20")), rfgr=0.0, agc=False)
        except Exception as e:
            print(f"  {ant:12s}  open FAILED: {str(e)[:60]}", flush=True); continue
        n = int(r.rate * 0.5)
        def score():
            x, rep = r.capture(n)
            if x is None or not rep.get("clean"): return float("nan"), 0.0
            return rs.comb_grid_db(x, r.rate, COMB), float(np.max(np.abs(np.real(x))))
        sdp1(False); o1, p1 = score()
        sdp1(True);  on, p2 = score()
        sdp1(False); o2, p3 = score()
        print(f"  {ant:12s}  OFF {o1:6.2f}/{o2:6.2f} -> ON {on:6.2f} dB   "
              f"delta {on-(o1+o2)/2:+6.2f}  drift {abs(o1-o2):4.2f}  adc_peak {p2:.3f}"
              f"{'   <== INJECTOR IS HERE' if on-(o1+o2)/2 > 6 else ''}", flush=True)
        del r
    sdp1(True)
print("  comb left ARMED at 32 kHz.", flush=True)
