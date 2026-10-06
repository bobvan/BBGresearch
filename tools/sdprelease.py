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

Usage:  sdprelease.py /dev/ptpN --pin 0 [--extts-chan N]      sdprelease.py --selftest

⚠ THE BORROWED EXTTS CHANNEL MUST BE A FREE ONE -- MEASURED 2026-10-03 03:01:57Z ON MADHAT.  The
first version defaulted `--extts-chan 0`.  The PTP core allows ONE pin per (function, channel), so
muxing SDP0 to EXTTS ch0 demoted the pin that already held it -- SDP2, ts2phc's GNSS PPS input --
to NONE, and the "disable EXTTS ch0" step then cleared the hardware enable for the very channel
ts2phc was listening on.  ts2phc went silent (zero journal lines, no error), the PHC free-ran at its
last adj, and the pin dump read `2 0 / 2 1 / 0 0 / 0 0`.  establish() had called this for pins 0 and
1 and was described as touching "pins 0 and 1 only" -- true of the pins it NAMES, false of the pins
it TOUCHES.  It never bit on NewHat because tm2servo reads the F9T over serial, not an EXTTS.
So: read the pin table FIRST, borrow a channel no OTHER pin holds, and REFUSE if none is free --
never steal.  Pure logic in choose_free_extts_chan(); `--selftest` runs it on that pin table.
"""
import argparse, fcntl, struct, sys

PTP_CLK_MAGIC = ord('=')
def _ioc(d, nr, size): return (d << 30) | (size << 16) | (PTP_CLK_MAGIC << 8) | nr
EXTTS1   = _ioc(1,  2, 16)     # _IOW, ptp_extts_request -- v1, no forced flags
EXTTS2   = _ioc(1, 11, 16)     # _IOW, ptp_extts_request -- v2, forces PTP_STRICT_FLAGS
PIN_SET2 = _ioc(1, 16, 96)     # _IOW, ptp_pin_desc
PF_NONE, PF_EXTTS = 0, 1
ENABLE, RISING, FALLING, STRICT = 1 << 0, 1 << 1, 1 << 2, 1 << 3

PIN_GET2 = _ioc(3, 15, 96)     # _IOWR, ptp_pin_desc
CAPS     = _ioc(2, 1, 80)      # _IOR, ptp_clock_caps
FUNC_NAME = {0: "NONE", 1: "EXTTS", 2: "PEROUT", 3: "PHYSYNC"}

def pin_set(fd, index, func, chan):
    fcntl.ioctl(fd, PIN_SET2, struct.pack("<64sIII5I", b"", index, func, chan, 0, 0,0,0,0))

def pin_get(fd, index):
    b = fcntl.ioctl(fd, PIN_GET2, struct.pack("<64sIII5I", b"", index, 0, 0, 0,0,0,0,0))
    _name, _idx, func, chan = struct.unpack("<64sIII5I", b)[:4]
    return func, chan

def caps(fd):
    f = struct.unpack("<iiiiiiiiii10i", fcntl.ioctl(fd, CAPS, bytes(80)))
    return dict(n_ext_ts=f[2], n_pins=f[5])

def read_pin_table(fd):
    c = caps(fd)
    return {i: pin_get(fd, i) for i in range(c["n_pins"])}, c["n_ext_ts"]

def choose_free_extts_chan(table, pin, n_ext_ts, want=None):
    """Pick an EXTTS channel to borrow for releasing `pin`, or refuse.

    table: {pin_index: (func, chan)} as the driver reports it.  A channel is BUSY if any OTHER
    pin holds (EXTTS, chan) -- that pin would be demoted to NONE by the core and its hardware
    enable cleared by our disable step.  A channel the target pin itself already holds is fine.
    Returns (chan, note) or (None, reason).  Pure: no ioctls, so it can be selftested on a
    constructed table -- which is how the MadHat case is pinned below.
    """
    busy = {chan: p for p, (func, chan) in table.items() if func == PF_EXTTS and p != pin}
    if want is not None:
        if want in busy:
            return None, (f"EXTTS ch{want} is held by SDP{busy[want]}; borrowing it would demote that pin "
                          f"to NONE and disable its hardware channel.  REFUSING -- pick a free channel.")
        return want, f"EXTTS ch{want} requested and free"
    for chan in range(n_ext_ts):
        if chan not in busy:
            return chan, (f"EXTTS ch{chan} is free" + (f" (busy: {', '.join(f'ch{c}=SDP{p}' for c, p in sorted(busy.items()))})" if busy else ""))
    return None, ("no free EXTTS channel: " + ", ".join(f"ch{c} is SDP{p}'s" for c, p in sorted(busy.items()))
                  + ".  REFUSING to release -- stop whatever holds a channel first, deliberately.")

def _selftest():
    # 1. Tonight's MadHat table: SDP0/1 PEROUT, SDP2 = ts2phc EXTTS ch0.  Releasing pin 0 must
    #    borrow ch1, and an explicit --extts-chan 0 must be REFUSED (this is the case that fired).
    madhat = {0: (2, 0), 1: (2, 1), 2: (PF_EXTTS, 0), 3: (0, 0)}
    assert choose_free_extts_chan(madhat, 0, 2)[0] == 1
    assert choose_free_extts_chan(madhat, 1, 2)[0] == 1
    assert choose_free_extts_chan(madhat, 0, 2, want=0)[0] is None
    assert choose_free_extts_chan(madhat, 0, 2, want=1)[0] == 1
    # 2. NewHat's table (no EXTTS anywhere): ch0 is fine, which is why this never fired there.
    assert choose_free_extts_chan({0: (2, 0), 1: (2, 1), 2: (0, 0), 3: (0, 0)}, 0, 2)[0] == 0
    # 3. Both channels held by other pins: refuse, name both holders.
    r = choose_free_extts_chan({0: (2, 0), 1: (2, 1), 2: (PF_EXTTS, 0), 3: (PF_EXTTS, 1)}, 0, 2)
    assert r[0] is None and "ch0 is SDP2" in r[1] and "ch1 is SDP3" in r[1], r
    # 4. The target pin itself holds EXTTS chN: that channel is not 'busy' for it.
    assert choose_free_extts_chan({0: (PF_EXTTS, 0), 1: (0, 0), 2: (PF_EXTTS, 1), 3: (0, 0)}, 0, 2)[0] == 0
    # ⚠ WHAT THIS SELFTEST CANNOT SEE (Survey, 2026-10-03): the damage on MadHat was TWO-fold -- the
    # table demotion (visible in sysfs) AND the hardware channel-enable clear by the DISABLE step
    # (invisible in sysfs; visible only as a silent ts2phc).  This test exercises the CHOICE only.
    # The fix is safe because the channel we borrow -- and later disable -- is by construction one no
    # other pin holds, so the disable can hit nobody.  A change that keeps this test green but moves
    # the preflight AFTER the first pin_set, or disables a channel other than the borrowed one,
    # would re-open the hole with the selftest still passing.  Prove the hardware half on a bench
    # with ts2phc live on the OTHER channel: run a release and count ts2phc journal lines over 15 s.
    print("selftest OK -- touches no device; the MadHat 2026-10-03 table refuses ch0 and borrows ch1")


def extts(fd, chan, flags, v2):
    fcntl.ioctl(fd, EXTTS2 if v2 else EXTTS1, struct.pack("<II2I", chan, flags, 0, 0))

ap = argparse.ArgumentParser()
ap.add_argument("dev", nargs="?")
ap.add_argument("--pin", type=int)
ap.add_argument("--extts-chan", type=int, default=None,
                help="EXTTS channel to borrow; default: the first one no OTHER pin holds. Refused if busy.")
ap.add_argument("--selftest", action="store_true")
a = ap.parse_args()
if a.selftest:
    _selftest(); sys.exit(0)
if a.dev is None or a.pin is None:
    ap.error("dev and --pin are required (or --selftest)")

import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__)))
from phcguard import require_writable; require_writable(a.dev)   # host-declared off-limits PHC (TimeHat)
fd = open(a.dev, "rb+", buffering=0)
# PREFLIGHT, before any ioctl that changes state: which EXTTS channel may we borrow?
table, n_ext_ts = read_pin_table(fd)
print("  pin table: " + "  ".join(f"SDP{i}={FUNC_NAME.get(f, f)} ch{c}" for i, (f, c) in sorted(table.items())))
chan, note = choose_free_extts_chan(table, a.pin, n_ext_ts, a.extts_chan)
if chan is None:
    sys.exit(f"  *** {note}\n  Nothing was changed.")
print(f"  {note}")
a.extts_chan = chan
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
