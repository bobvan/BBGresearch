#!/usr/bin/env python3
"""combmeter -- live comb level, for wiggling connectors while you watch.

Point it at a dongle, arm SDP1, and it prints a comb-presence number about once a
second with a bar. Flex one connector or cable at a time; an intermittent shows up as
the bar moving. This localises the fault instead of guessing which connector it is.

WHY IT MEASURES A TOGGLE RATIO AND NOT A LEVEL. At MF the AM band is dense and
`comb_grid_db` reads tens of dB with NO comb present -- the raster puts carriers in only
16 phase positions out of 32768, so the statistic compares one carrier group against
another. An absolute level here is meaningless. So this establishes an OFF baseline once
at startup, then reports every reading as an excess over that baseline.

DEFAULT TUNE IS 925 kHz, where the comb is known to be present as of 2026-09-22.
Use --freq to walk up in frequency once MF is stable: the comb's own envelope is 1/f, so
a line at 10 MHz is intrinsically 20.7 dB below one at 925 kHz before any fault. That is
why "present at MF, absent at 10 MHz" does NOT by itself mean the loss is
frequency-dependent -- a flat 20 dB loss produces exactly the same observation.
"""
import argparse, os, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import require_signals as rs
import rtldirect
from radiolock import radio


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--resource", default="rtl=BBG0")
    ap.add_argument("--index", type=int, default=0)
    ap.add_argument("--freq", type=float, default=925e3)
    ap.add_argument("--rate", type=float, default=2.4e6)
    ap.add_argument("--comb-hz", type=float, default=32000.0)
    ap.add_argument("--secs", type=float, default=0.5)
    ap.add_argument("--minutes", type=float, default=20.0)
    a = ap.parse_args()

    n = int(a.rate * a.secs)
    dev = "/dev/ptp0"
    print(f"tune {a.freq/1e6:.3f} MHz   comb {a.comb_hz/1000:g} kHz   {a.secs}s blocks")
    with radio("combmeter", what="live comb level for connector wiggling",
               resource=a.resource), radio("combmeter", what="arming SDP1",
                                           device="comb"):
        d = rtldirect.Rtl(index=a.index, rate=a.rate, freq=a.freq, direct=2)
        try:
            rs.off(dev, 1, 1, "sdpout.py", True); time.sleep(1.0)
            base = np.median([rs.comb_grid_db(d.capture(n)[0], a.rate, a.comb_hz)
                              for _ in range(3)])
            print(f"OFF baseline {base:+.2f} dB  (meaningless alone -- excess over it is "
                  f"the signal)\n")
            rs.arm(dev, 1, 1, a.comb_hz, "sdpout.py", True); time.sleep(1.0)
            end = time.time() + a.minutes * 60
            best = -99.0
            while time.time() < end:
                v = rs.comb_grid_db(d.capture(n)[0], a.rate, a.comb_hz) - base
                best = max(best, v)
                bar = "#" * max(0, min(60, int(v)))
                print(f"  {time.strftime('%H:%M:%S')}  {v:+7.2f} dB  peak {best:+6.2f}  "
                      f"|{bar}", flush=True)
        finally:
            rs.off(dev, 1, 1, "sdpout.py", True)
            d.close()
            print("\nSDP1 left DISARMED.")


if __name__ == "__main__":
    main()
