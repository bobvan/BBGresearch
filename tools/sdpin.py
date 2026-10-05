#!/usr/bin/env python3
"""sdpin -- timestamp external edges arriving on an Intel NIC's SDP pin (EXTTS).

WHAT IT IS FOR

  * testptp's EXTTS function without compiling the kernel's C tool.
  * Answering "is this header pin actually wired to that SDP?" -- a pin that cannot be driven
    as an OUTPUT may still work as an INPUT, so this is the complement of sdpout.py.
  * Measuring a PPS source's pulse width and period in the PHC's own scale, which falls out
    of the timestamps for free and is a useful cross-check on the local oscillator.

USAGE

  sdpin.py /dev/ptpN --pins 2,3 [--seconds 12]      # at most 2: the parts have 2 EXTTS channels

TWO GOTCHAS, BOTH MEASURED ON igb / i210 / kernel 6.18.39

  1. USE THE v1 IOCTL.  PTP_EXTTS_REQUEST2 forces PTP_STRICT_FLAGS on and rejects a request
     with no edge bit set.  This igb rejects any flag beyond PTP_ENABLE_FEATURE, so v2 gives
     EOPNOTSUPP with an edge and EINVAL without one -- a dead end in both directions.  v1
     passes flags through and works.

  2. BOTH EDGES ARE TIMESTAMPED, because PTP_RISING_EDGE is rejected.  Budget 2 events per
     pulse, and compute the period from every OTHER event.  Taking consecutive gaps instead
     reports `period - pulse_width`: on a 5 ms pulse that reads 0.994970 s and implies a
     5000 ppm clock error.  0.994970 + 0.005000 = 0.999970 gives it away.

  A NULL FROM THIS TOOL MEANS NOTHING WITHOUT A POSITIVE CONTROL.  A detector that has only
  ever returned zero is indistinguishable from a broken one.  Apply the source to a pin known
  to be wired before believing a pin that reports nothing -- four consecutive nulls were
  recorded here before the control was run, and none of them were evidence.

  Full account: docs/reference/i210-t1-sdp-header.md
"""
import argparse, fcntl, os, select, struct, sys, time

PTP_CLK_MAGIC = ord('=')
def _ioc(d, nr, size): return (d << 30) | (size << 16) | (PTP_CLK_MAGIC << 8) | nr
EXTTS1   = _ioc(1,  2, 16)
PIN_SET2 = _ioc(1, 16, 96)
PF_NONE, PF_EXTTS = 0, 1
ENABLE = 1 << 0
EVENT_FMT, EVENT_SZ = "<qII I I 2I", 32      # ptp_clock_time{s64 sec,u32 nsec,u32 rsv} idx flags rsv[2]

def pin_set(fd, index, func, chan):
    fcntl.ioctl(fd, PIN_SET2, struct.pack("<64sIII5I", b"", index, func, chan, 0, 0,0,0,0))

def extts(fd, chan, flags):
    fcntl.ioctl(fd, EXTTS1, struct.pack("<II2I", chan, flags, 0, 0))

ap = argparse.ArgumentParser()
ap.add_argument("dev")
ap.add_argument("--pins", required=True, help="comma-separated SDP indices, e.g. 2,3")
ap.add_argument("--seconds", type=float, default=10.0)
a = ap.parse_args()

pins = [int(x) for x in a.pins.split(",")]
if len(pins) > 2:
    sys.exit("  the i210 has only 2 EXTTS channels")

import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__)))
from phcguard import require_writable; require_writable(a.dev)   # host-declared off-limits PHC (TimeHat)
fd = open(a.dev, "rb+", buffering=0)
armed = []
for chan, pin in enumerate(pins):
    pin_set(fd, pin, PF_EXTTS, chan)
    try:
        extts(fd, chan, ENABLE)
        armed.append((chan, pin))
        print(f"  EXTTS chan {chan} <- SDP{pin}   armed")
    except OSError as e:
        print(f"  EXTTS chan {chan} <- SDP{pin}   FAILED: {e}")
if not armed:
    sys.exit("  nothing armed")

print(f"  listening {a.seconds:.0f} s ...")
events = {c: [] for c, _ in armed}
deadline = time.time() + a.seconds
while time.time() < deadline:
    r, _, _ = select.select([fd], [], [], max(0.0, deadline - time.time()))
    if not r:
        break
    buf = os.read(fd.fileno(), EVENT_SZ)
    if len(buf) < EVENT_SZ:
        continue
    sec, nsec, _rsv, idx, _flags, _r0, _r1 = struct.unpack(EVENT_FMT, buf)
    events.setdefault(idx, []).append(sec + nsec * 1e-9)

print()
for chan, pin in armed:
    t = events.get(chan, [])
    print(f"  SDP{pin} (chan {chan}): {len(t)} events")
    if len(t) >= 2:
        d = [t[i+1] - t[i] for i in range(len(t) - 1)]
        short = [x for x in d if x < 0.4]
        if short:
            print(f"      pulse width  {min(short)*1e3:.3f} .. {max(short)*1e3:.3f} ms  (n={len(short)})")
        # BOTH edges are timestamped, so consecutive diffs alternate pulse-width and
        # (period - pulse width).  The PERIOD is every OTHER event.  Taking consecutive
        # long gaps reports (period - width) and understates the period by the width --
        # which looked like a 5000 ppm clock error until the arithmetic was checked.
        rise = t[::2]
        if len(rise) >= 2:
            pd = [rise[i+1] - rise[i] for i in range(len(rise) - 1)]
            mean = sum(pd) / len(pd)
            print(f"      period       {min(pd):.6f} .. {max(pd):.6f} s  (n={len(pd)}, mean {mean:.9f})")
            if 0.5 < mean < 2.0:
                print(f"      implied clock error {(1.0/mean - 1.0)*1e6:+.2f} ppm vs the source")
            if 0.99 < mean < 1.01:
                print(f"      *** looks like 1 PPS ***")
        for x in t[:4]:
            print(f"      t = {x:.9f}")

for chan, pin in armed:
    try: extts(fd, chan, 0)
    except OSError: pass
    pin_set(fd, pin, PF_NONE, 0)
print("  released.")
