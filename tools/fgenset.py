#!/usr/bin/env python3
"""Set JDS8000 CH1 sine frequency and amplitude (open-circuit Vpp), offset 0, then read back.  One port open per call.
Usage: fgenset.py <freq_hz> <mvpp>"""
import sys, os
sys.path.insert(0, os.path.expanduser("~/bbg/dev/tools"))
from jds8000 import JDS8000
hz, mv = float(sys.argv[1]), int(sys.argv[2])
with JDS8000(who="caleb", what="Fluke 117 AC-volts anchor", allow_writes=True) as g:
    g.write(11, "0")                                   # sine (verified register)
    g.write(13, "%012d,0" % round(hz * 1000))          # frequency in mHz (verified register)
    g.write(15, "%05d" % mv)                           # amplitude mVpp (read-back checked below)
    c = g.channel(1)
    print("  CH1 read back: wave %s  %.3f Hz (flag %s)  %d mVpp  offset_raw %s  -> expect %.4f V rms open-circuit"
          % (c["waveform"], c["frequency_hz"], c["freq_flag"], c["amplitude_mvpp"], c["offset_raw"], c["amplitude_mvpp"] / 1000 / (2 * 2 ** 0.5)))
