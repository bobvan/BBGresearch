#!/usr/bin/env python3
"""X310 WBX at one tune on the test leg: two gains, a FRESH device per gain (set_rx_gain can be confirmed by the getter
without taking effect: 2026-09-24), external reference asserted, loss judged on the receiver's own timestamps.
Caleb, 2026-12-03.  Writes complex64 .npy and a JSON of conditions to --out.  Takes the `usrp` lock for the whole run.
  x310_587_look.py --antenna RX2|TX/RX --freq 587e6 --reductions 21,11 --out DIR [--rate 4e6] [--seconds 2]"""
import argparse, json, os, sys, time
ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("--antenna", required=False); ap.add_argument("--freq", type=float, default=587e6)
ap.add_argument("--reductions", default="21,11"); ap.add_argument("--rate", type=float, default=4e6); ap.add_argument("--seconds", type=float, default=2.0)
ap.add_argument("--out"); ap.add_argument("--tools", default=os.path.expanduser("~/caleb-x310/main-tools"))
g = ap.parse_args()                                                                        # --help ends HERE
if not (g.antenna and g.out): ap.error("--antenna and --out are required")
sys.path.insert(0, g.tools); import numpy as np
from x310cap import X310
from radiolock import radio
os.makedirs(g.out, exist_ok=True); rec = {"freq": g.freq, "rate": g.rate, "antenna": g.antenna, "runs": []}
with radio("caleb", "X310 WBX same-leg control at %.0f MHz" % (g.freq / 1e6), device="usrp"):
    for red in [float(x) for x in g.reductions.split(",")]:
        x = X310(rate=g.rate, freq=g.freq, gain_reduction=red, subdev_match="WBX", antenna=g.antenna)
        c = x.conditions(); iq, rep = x.capture(int(g.rate * g.seconds), bulk=200000); x.close()
        iq = iq[int(0.1 * g.rate):]
        fn = os.path.join(g.out, "x310_%dMHz_red%g.npy" % (g.freq / 1e6, red)); np.save(fn, iq)
        pk = float(np.max(np.abs(iq.real)).max()); pk = max(pk, float(np.max(np.abs(iq.imag))))
        r = dict(conditions=c, report={k: rep[k] for k in rep if k != "timestamp_gaps"}, gaps=len(rep.get("timestamp_gaps", [])),
                 peak_abs=pk, rms=float(np.sqrt(np.mean(np.abs(iq) ** 2))), file=fn, t_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        rec["runs"].append(r)
        print("  reduction %g dB: gain %s, %s/%s, ref_locked %s, rate %.0f, freq %.0f; clean %s, lost %s; peak %.3f, rms %.4f" % (
            red, c["gain_db"], c["clock_source"], c["time_source"], c["ref_locked"], c["rate_hz"], c["freq_hz"], rep.get("clean"), rep.get("lost_samples_ts"), pk, r["rms"]))
json.dump(rec, open(os.path.join(g.out, "conditions.json"), "w"), default=str)
