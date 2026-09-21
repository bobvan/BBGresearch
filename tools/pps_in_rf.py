#!/usr/bin/env python3
"""Is the 1 PPS reaching the receiver? Toggle SDP0 OFF/ON/OFF and require the reading to follow.

MINIMAL FOOTPRINT ON A SHARED BENCH. Touches SDP0 only -- the comb on SDP1 is not toggled and
not disturbed -- and needs ~20 s of one dongle. Leaves the PPS ARMED whatever the outcome.

WHY IT IS BEING RE-RUN. The earlier "PPS absent" came from a detector that did not fold at all
(it took the strongest envelope sample and looked one second away, over-decimated by 64x). That
detector was replaced; this is the first hardware run of the replacement. The replacement is
**phase-blind by construction** -- it folds at the dongle's half-second and takes the maximum
over ALL phases -- so an absent result here is about the RF path, not about where the edge sits.
Verified: 1938-1945 sigma for a pulse at 0.000, 0.123, 0.250 or 0.4999 s into the second,
against 5.7 sigma with no pulse at all.

Usage: pps_in_rf.py [--serial BBG1] [--gain 29.7] [--chan 22]
"""
import sys, os, argparse
sys.path.insert(0, "/home/bob")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pn511_core as P
import require_signals as RS
from radiolock import radio as _radio
from rtldirect import Rtl, serial_of, _lib
from pair_long import RATE

ap = argparse.ArgumentParser()
ap.add_argument("--serial", default="BBG1")
ap.add_argument("--gain", type=float, default=29.7)
ap.add_argument("--chan", type=int, default=22)
ap.add_argument("--freq", type=float, default=None,
                help="tune here instead of the channel. A PPS is TWO broadband edges per "
                     "second against the comb's 32000 concentrated into lines, so a UHF null "
                     "needs a low-frequency positive control before it means anything.")
ap.add_argument("--ptp-dev", dest="ptp_dev", default="/dev/ptp0")
A = ap.parse_args()

idx = next(i for i in range(_lib.rtlsdr_get_device_count()) if serial_of(i) == A.serial)
tune = A.freq if A.freq else P.channel_edge(A.chan) + P.PILOT_OFFSET + 0.9e6
sd = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sdpout.py")

def probe():
    RX = Rtl(index=idx, rate=RATE, freq=tune, direct=0, gain=A.gain)
    try:
        return RX.capture(int(RATE * 3.0))[0]        # >= 2.4 s: two PPS pulses minimum
    finally:
        RX.close()

with _radio("bbgresearch-survey-11", "PPS-in-RF toggle, SDP0 only, ~20 s",
            resource=f"rtl={A.serial}"):
    import time
    def stamp(tag):
        t = time.time()
        print(f"  {tag} {t:.3f}  ({time.strftime('%H:%M:%S', time.gmtime(t))}."
              f"{int((t%1)*1000):03d} UTC)", flush=True)
        return t
    print(f"  toggling SDP0 only (comb on SDP1 untouched), {A.serial} at {tune/1e6:.3f} MHz",
          flush=True)
    # STAMP BOTH EDGES OF THE WINDOW. The corruption this could cause elsewhere is SILENT --
    # a block spanning the outage comes back looking fine -- so bounding it to the two or
    # three blocks that actually overlap requires a timestamp somebody else can filter on.
    t_start = stamp("WINDOW OPEN ")
    try:
        r = RS.require_comb_pps(probe, RATE, dev=A.ptp_dev, sdpout=sd,
                                need_comb=False, need_pps=True)
        p = r["pps"]
        print(f"  PPS IS IN THE RF PATH: OFF {p['off1']:.1f}/{p['off2']:.1f} -> ON {p['on']:.1f}"
              f"  (delta {p['delta']:+.1f}, bracket drift {p['drift']:.1f})")
    except RS.SignalAbsent as e:
        print(f"  REFUSED -- and this time it means the RF path:\n    {e}")
    finally:
        t_end = stamp("WINDOW CLOSE")
        print(f"  SDP0 was toggled between {t_start:.3f} and {t_end:.3f} "
              f"({t_end-t_start:.1f} s) -- drop any block overlapping that span.")
