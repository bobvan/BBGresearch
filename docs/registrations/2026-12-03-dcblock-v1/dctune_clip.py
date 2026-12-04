#!/usr/bin/env python3
"""DC-tune clip check of the X310 BasicRX port A (the 09-24 rule: a square wave clips at DC where a tuned check sees
nothing). Caleb, 2026-12-03. Takes the usrp lock. --help ends before hardware."""
import argparse, sys, os, time, json
ap = argparse.ArgumentParser(); ap.add_argument("--label", default=""); ap.add_argument("--seconds", type=float, default=1.0); g = ap.parse_args()
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from x310cap import X310
from radiolock import radio
with radio("caleb", "DC-tune clip check, BasicRX A", device="usrp"):
    x = X310(rate=6.25e6, freq=0.0, gain_reduction=0.0, subdev_match="Basic", antenna="A")
    c = x.conditions(); iq, rep = x.capture(int(6.25e6 * g.seconds), bulk=1 << 20); x.close()
iq = iq[int(0.05 * 6.25e6):]; a = np.maximum(np.abs(iq.real), np.abs(iq.imag))
r = dict(t=time.strftime("%H:%M:%SZ", time.gmtime()), label=g.label, antenna=c["antenna"], freq=c["freq_hz"], gain=c["gain_db"],
         peak=float(a.max()), frac_over_0p9=float(np.mean(a > 0.9)), frac_at_rails=float(np.mean(a >= 0.999)), rms=float(np.sqrt(np.mean(np.abs(iq) ** 2))), clean=rep.get("clean"))
print(json.dumps(r))
