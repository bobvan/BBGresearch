#!/usr/bin/env python3
"""sdprelease -- truly release an SDP from PEROUT output on the i210/igb.

WHY THIS EXISTS.  `igb_pin_perout()` sets `ts_sdp_en[pin]` in TSSDP and NEVER clears the bit
for any other pin, and the PEROUT disable path (on == 0) touches only TSAUXC.  So TSSDP
routing is CUMULATIVE: once a pin has carried a PEROUT it keeps mirroring that channel, and
muxing the channel onto a different pin ADDS a second output instead of moving it.  Setting
the pin's function to PTP_PF_NONE does not help -- pin_set only calls the driver's verify(),
which touches no hardware.

The only code path that clears the bit is `igb_pin_extts()`:

    /* Make sure this pin is not enabled as an output. */
    tssdp &= ~ts_sdp_en[pin];

...and it runs only when an EXTTS channel is actually ENABLED on that pin.  So the release
sequence is: mux the pin to EXTTS, enable EXTTS (which clears the output enable), disable
EXTTS again, then drop the pin to NONE.

IOCTL VERSION MATTERS.  PTP_EXTTS_REQUEST2 forces PTP_STRICT_FLAGS on and rejects a request
with no edge bit set.  An older igb rejects any flag beyond PTP_ENABLE_FEATURE, so v2 gives
EOPNOTSUPP with an edge and EINVAL without one -- a dead end in both directions.  The v1
ioctl passes flags through untouched and is the one that works.

Usage:  sdprelease.py /dev/ptpN --pin 0 [--extts-chan 0]
"""
import argparse, fcntl, struct, sys

PTP_CLK_MAGIC = ord('=')
def _ioc(d, nr, size): return (d << 30) | (size << 16) | (PTP_CLK_MAGIC << 8) | nr
EXTTS1   = _ioc(1,  2, 16)     # _IOW, ptp_extts_request -- v1, no forced flags
EXTTS2   = _ioc(1, 11, 16)     # _IOW, ptp_extts_request -- v2, forces PTP_STRICT_FLAGS
PIN_SET2 = _ioc(1, 16, 96)     # _IOW, ptp_pin_desc
PF_NONE, PF_EXTTS = 0, 1
ENABLE, RISING, FALLING, STRICT = 1 << 0, 1 << 1, 1 << 2, 1 << 3

def pin_set(fd, index, func, chan):
    fcntl.ioctl(fd, PIN_SET2, struct.pack("<64sIII5I", b"", index, func, chan, 0, 0,0,0,0))

def extts(fd, chan, flags, v2):
    fcntl.ioctl(fd, EXTTS2 if v2 else EXTTS1, struct.pack("<II2I", chan, flags, 0, 0))

ap = argparse.ArgumentParser()
ap.add_argument("dev"); ap.add_argument("--pin", type=int, required=True)
ap.add_argument("--extts-chan", type=int, default=0)
a = ap.parse_args()

fd = open(a.dev, "rb+", buffering=0)
print(f"  pin {a.pin}: mux -> EXTTS chan {a.extts_chan}")
pin_set(fd, a.pin, PF_EXTTS, a.extts_chan)

used_v2 = None
for flags, v2 in ((ENABLE | RISING | STRICT, True), (ENABLE | RISING, True),
                  (ENABLE, False), (ENABLE | RISING, False)):
    try:
        extts(fd, a.extts_chan, flags, v2)
        print(f"  EXTTS enabled (v{2 if v2 else 1}, flags 0x{flags:x})"
              f" -> TS_SDP{a.pin}_EN cleared")
        used_v2 = v2
        break
    except OSError as e:
        print(f"  v{2 if v2 else 1} flags 0x{flags:x} rejected: {e}")

if used_v2 is None:
    pin_set(fd, a.pin, PF_NONE, 0)
    sys.exit("  *** could not enable EXTTS; output enable NOT cleared")

try:
    extts(fd, a.extts_chan, 0, used_v2)
    print("  EXTTS disabled")
except OSError as e:
    print(f"  WARNING: could not disable EXTTS: {e}")

pin_set(fd, a.pin, PF_NONE, 0)
print(f"  pin {a.pin} -> none.  Output genuinely released.")
