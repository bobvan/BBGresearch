#!/usr/bin/env python3
"""Where in a capture does the X310's ADC peak sit?  Start-of-stream transient vs steady signal."""
import sys, numpy as np
sys.path.insert(0, "/home/bob/caleb-x310"); sys.path.insert(1, "/home/bob/tools")
from radiolock import radio
from x310cap import X310
with radio("caleb", "X310 peak-location check", device="usrp"):
    r = X310(rate=12.5e6, freq=50e6, subdev_match="WBX", antenna="RX2")
    try:
        for fc, g in [(50e6, 31.5), (50e6, 15.5), (30e6, 31.5), (600e6, 31.5)]:
            r.u.set_rx_gain(g, r.ch); r.set_freq(fc) if hasattr(r, "set_freq") else None
            for rep_i in range(2):
                x, rep = r.capture(int(0.5 * r.rate))
                a = np.abs(x); k = np.argmax(a); n5 = int(0.005 * r.rate)
                print(f"{fc/1e6:6.0f} MHz g{g:4.1f} try{rep_i}  peak {a.max():.4f} at sample {k} ({k/r.rate*1e3:.3f} ms)  "
                      f"first5ms {a[:n5].max():.4f}  rest {a[n5:].max():.4f}  rms {np.sqrt(np.mean(a**2)):.5f}  clean={rep['clean']}")
    finally:
        r.close()
