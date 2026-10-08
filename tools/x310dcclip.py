#!/usr/bin/env python3
"""DC clip check for an X310 board: tune to 0 Hz so a square wave's flat tops are in band (CLAUDE.md: a clip gate at the measurement
tune is blind to a low-frequency overload).  Settled samples only (first 5 ms dropped: stream-start transient)."""
import sys, os, argparse
ap = argparse.ArgumentParser(); ap.add_argument("--subdev", default="LF"); ap.add_argument("--antenna", default="A")
ap.add_argument("--gains", type=float, nargs="+", default=[0, 6]); a = ap.parse_args()
sys.path.insert(0, os.path.expanduser("~/caleb-x310")); sys.path.insert(1, os.path.expanduser("~/tools"))
import numpy as np
from radiolock import radio
from x310cap import X310
FS = 3.125e6
with radio("caleb", "X310 %s DC clip check" % a.subdev, device="usrp"):
    for g in a.gains:
        r = X310(rate=FS, freq=0.0, subdev_match=a.subdev, antenna=a.antenna)
        try:
            r.u.set_rx_gain(g, r.ch); x, rep = r.capture(int(0.5 * FS)); g_rb = float(r.u.get_rx_gain(r.ch))
        finally:
            r.close()
        x = x[int(0.005 * FS):]; m = np.maximum(np.abs(x.real), np.abs(x.imag))
        print("  %s gain %.1f (rb %.1f): settled peak |I|,|Q| %.4f  rms %.4f  frac >= 0.99 FS %.5f%%  clean=%s"
              % (a.subdev, g, g_rb, m.max(), np.sqrt(np.mean(np.abs(x) ** 2)), 100 * np.mean(m >= 0.99), rep.get("clean")))
