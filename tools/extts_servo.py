#!/usr/bin/env python3
"""extts_servo.py -- discipline a PHC to a PPS on one of its own EXTTS pins (ad hoc mode only).

The lead, 2026-12-04, for LonSky: ts2phc 4.2 with the generic source skipped every pulse there (it reads each
event ~340 ms late and checks the READ time against the pulse-width window), while the same config runs on NewHat.
This uses our own pieces: tm2servo's Phc (clock_adjtime, with the i210's sign-inverted ADJ_SETOFFSET handled) and
PePPAR-Fix's PIServo (verbatim there, our sign), and sdpin's EXTTS ioctls.

  extts_servo.py /dev/ptpN --pin 1 [--chan 0] [--pulsewidth-ms 5] [--seconds 0] [--log FILE]

The i210 timestamps BOTH edges whatever the flags.  We keep the edge within +-pulsewidth/2 of a PHC second (the
rising edge of a PPS whose rising edge is on the second) and drop the other, so the declared pulse width must be the
MEASURED one (the ts2phc-pulsewidth-midpoint trap).  Phase = PHC time of that edge, signed to +-500 ms.  The first
sample farther than 20 us from zero is STEPPED once (only then), and frequency steers from there; nothing steps again.
A step kills a frequency-mode PEROUT (the comb): establish the comb AFTER this has locked, never before.
Refuses a PHC that phcguard marks off-limits, and never makes a pin an output."""
import argparse, fcntl, os, select, struct, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "bbg"))
from tm2servo import Phc, PIServo                                   # noqa: E402

PTP_CLK_MAGIC = ord('=')
def _ioc(d, nr, size): return (d << 30) | (size << 16) | (PTP_CLK_MAGIC << 8) | nr
EXTTS1, PIN_SET2 = _ioc(1, 2, 16), _ioc(1, 16, 96)
PF_EXTTS, ENABLE = 1, 1
EVENT_FMT, EVENT_SZ = "<qII I I 2I", 32

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dev"); ap.add_argument("--pin", type=int, required=True); ap.add_argument("--chan", type=int, default=0)
    ap.add_argument("--pulsewidth-ms", type=float, default=5.0); ap.add_argument("--seconds", type=float, default=0.0)
    ap.add_argument("--kp", type=float, default=0.704); ap.add_argument("--ki", type=float, default=0.256)
    ap.add_argument("--log")
    a = ap.parse_args()                                               # --help ends here, before any device is opened
    try:
        from phcguard import require_writable
        require_writable(a.dev)
    except ImportError:
        pass
    win = int(a.pulsewidth_ms * 1e6 / 2)
    fd = open(a.dev, "rb+", buffering=0)
    fcntl.ioctl(fd, PIN_SET2, struct.pack("<64sIII5I", b"", a.pin, PF_EXTTS, a.chan, 0, 0, 0, 0, 0))
    fcntl.ioctl(fd, EXTTS1, struct.pack("<II2I", a.chan, ENABLE, 0, 0))
    phc = Phc(a.dev); f0 = phc.get_freq_ppb()
    servo = PIServo(a.kp, a.ki, initial_freq=f0); stepped = False
    log = open(a.log, "a") if a.log else None
    print(f"  EXTTS chan {a.chan} <- SDP{a.pin}; keep edges within +-{win/1e6:.1f} ms of the second; start adjfine {f0:+.1f} ppb", flush=True)
    t_end = time.monotonic() + a.seconds if a.seconds > 0 else None
    n = 0; prev = None; want_after_step = None
    def step_plain(ns):
        """ADJ_SETOFFSET with the PLAIN sign, then verify on the next rising edge.  MEASURED 2026-12-04 on LonSky
        (i210, kernel 6.18.65): ADJ_SETOFFSET is NOT inverted -- tm2servo's step_ns (which inverts, measured
        inverted 2026-09-19 on an older kernel) moved the phase +7.98 ms when asked for -7.98 ms.  So the sign is a
        property of the kernel, not the part: never assume it, verify it."""
        from tm2servo import Timex, ADJ_SETOFFSET, ADJ_NANO
        tx = Timex(); tx.modes = ADJ_SETOFFSET | ADJ_NANO
        sec_ = int(ns // 1_000_000_000); tx.time_sec, tx.time_usec = sec_, int(ns - sec_ * 1_000_000_000)
        phc._adj(tx)
    while t_end is None or time.monotonic() < t_end:
        r, _, _ = select.select([fd], [], [], 2.0)
        if not r:
            print("  no event in 2 s", flush=True); continue
        buf = os.read(fd.fileno(), EVENT_SZ * 16)
        for i in range(0, len(buf) - EVENT_SZ + 1, EVENT_SZ):
            sec, nsec, _r, idx, _fl, _a, _b = struct.unpack(EVENT_FMT, buf[i:i+EVENT_SZ])
            if idx != a.chan:
                continue
            ph = nsec if nsec < 500_000_000 else nsec - 1_000_000_000      # PHC ahead of the pulse = positive
            pw = int(a.pulsewidth_ms * 1e6)
            t_ev = sec * 1_000_000_000 + nsec
            is_falling = prev is not None and abs((t_ev - prev) - pw) < 200_000   # 5 ms after the previous edge
            prev = t_ev
            if is_falling:
                continue                                                  # only rising edges carry the second
            if want_after_step is not None:
                if abs(ph) > abs(want_after_step) / 2:
                    sys.exit(f"  STEP DID NOT TAKE: asked to bring {want_after_step:+d} ns to zero, now {ph:+d} ns "
                             "(wrong sign on this kernel?). Nothing further steered.")
                print(f"  step verified: next rising edge at {ph:+d} ns", flush=True); want_after_step = None
            if not stepped and abs(ph) > 20_000:
                step_plain(-ph); stepped = True; want_after_step = ph
                print(f"  STEP {-ph:+d} ns (once, plain sign)", flush=True); servo.reset(phc.get_freq_ppb()); continue
            if abs(ph) > win:
                continue
            stepped = True
            f = servo.update(float(-ph), 1.0)                             # PHC ahead -> slow it: our plant, tm2servo's sign
            phc.set_freq_ppb(f); n += 1
            if log:
                log.write(f"{time.time():.3f},{sec},{ph},{f:.1f}\n"); log.flush()
            if n % 10 == 1 or abs(ph) > 1000:
                print(f"  {n:6d}  phase {ph:+9d} ns  freq {f:+12.1f} ppb", flush=True)

if __name__ == "__main__":
    main()
