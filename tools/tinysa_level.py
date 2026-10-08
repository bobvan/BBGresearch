#!/usr/bin/env python3
"""Level of one CW line on the tinySA, the pad-cal way: internal attenuator fixed at 10 dB, 51-point scans of +-50 kHz,
peak per scan, mean of N scans (the 0.5 dB reporting grid dithers, so one read is not a level).  Usage: tinysa_level.py <hz> [n]"""
import sys, os, json, time
sys.path.insert(0, os.path.expanduser("~/bbg/dev/tools"))
import numpy as np
from tinysa import TinySA
hz = float(sys.argv[1]); n = int(sys.argv[2]) if len(sys.argv) > 2 else 20
with TinySA(what="generator level consistency check") as t:
    t.cmd("attenuate 10"); c = t.conditions(); pk = []
    for i in range(n):
        f, v = t.scan(hz - 50e3, hz + 50e3, 51, quiet_s=6.0)
        if v is not None: pk.append(float(v.max()))
    pk = np.array(pk)
    print("  conditions:", c)
    print("  %d scans at %.6f MHz: peak mean %.2f dBm, sd %.2f, min %.1f, max %.1f" % (len(pk), hz / 1e6, pk.mean(), pk.std(ddof=1), pk.min(), pk.max()))
    json.dump({"hz": hz, "peaks": pk.tolist(), "conditions": c, "t": time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())},
              open(os.path.expanduser("~/combprove/tinysa-level-%d-%s.json" % (hz, time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()))), "w"))
