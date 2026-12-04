#!/usr/bin/env python3
"""extts_servo.py -- discipline a PHC to a PPS on one of its own EXTTS pins (ad hoc mode only).

The lead, 2026-12-04, for LonSky: ts2phc 4.2 with the generic source skipped every pulse there (it read each event
~340 ms late and checks the READ time against the pulse-width window; cause open), while the same config runs on
NewHat.  Built from our own pieces: tm2servo's Phc (whose step_ns MEASURES the kernel's ADJ_SETOFFSET sign and verifies
every step) and PIServo (PePPAR-Fix's, our sign), and sdpin's EXTTS ioctls.

  extts_servo.py /dev/ptpN --pin 1 [--chan 0] [--pulsewidth-ms 5] [--seconds 0] [--log FILE] [--max-lost 10]

EDGES.  The i210 timestamps BOTH edges whatever the flags.  An edge is RISING only when the NEXT edge arrives one pulse
width later (one edge of lookahead): the first of such a pair is the rising edge (the PPS's second), the second is the
falling one.  An edge whose pair is not seen is not used.  So a start inside the pulse, or right after a step, can never
lock onto the falling edge (Caleb's review, 2026-12-04: the earlier "the first event is rising" rule would have locked
5 ms off the second whenever the start fell inside the pulse).  The declared pulse width must be the MEASURED one.

STEPS.  The first confirmed rising edge farther than 20 us from zero is stepped once (step_ns verifies the PHC moved
by what was asked).  Pairing restarts after the step, and the step is accepted only if the next CONFIRMED rising edge
sits within a tenth of the step's size of zero.  Nothing steps again.  A step kills a frequency-mode PEROUT: establish
the comb AFTER lock, never before.

LOSS OF LOCK IS LOUD.  After lock, every confirmed rising edge beyond +-pulsewidth/2 is printed and counted; --max-lost
in a row exits non-zero (the servo would otherwise run on, steering nothing, looking healthy).

Refuses a PHC that phcguard marks off-limits, and refuses to run at all if that guard cannot be loaded (fail closed).
Never makes a pin an output."""
import argparse, fcntl, os, select, struct, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "src", "bbg"))
from tm2servo import Phc, PIServo                                   # noqa: E402
try:
    from phcguard import require_writable                            # noqa: E402
except ImportError as e:
    sys.exit(f"  REFUSING: the PHC guard (src/bbg/phcguard.py) could not be loaded ({e}); it protects PHCs that are "
             "off-limits (TimeHat's).  Fix the path; this tool does not run unguarded.")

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
    ap.add_argument("--max-lost", type=int, default=10); ap.add_argument("--log")
    a = ap.parse_args()                                               # --help ends here, before any device is opened
    if 350.0 <= a.pulsewidth_ms <= 650.0:
        sys.exit(f"  REFUSING --pulsewidth-ms {a.pulsewidth_ms}: near half a second, rising-to-falling and falling-to-rising "
                 "are both about 500 ms, so the pair test cannot tell the edges apart and could lock 500 ms off the second "
                 "(Caleb's review).  Set the PPS source to a short pulse (u-blox: CFG-TP) and declare the MEASURED width.")
    require_writable(a.dev)
    pw = int(a.pulsewidth_ms * 1e6); win = pw // 2; tol = 200_000
    fd = open(a.dev, "rb+", buffering=0)
    fcntl.ioctl(fd, PIN_SET2, struct.pack("<64sIII5I", b"", a.pin, PF_EXTTS, a.chan, 0, 0, 0, 0, 0))
    fcntl.ioctl(fd, EXTTS1, struct.pack("<II2I", a.chan, ENABLE, 0, 0))
    phc = Phc(a.dev); f0 = phc.get_freq_ppb(); servo = PIServo(a.kp, a.ki, initial_freq=f0)
    log = open(a.log, "a") if a.log else None
    print(f"  EXTTS chan {a.chan} <- SDP{a.pin}; pulse width {a.pulsewidth_ms} ms; start adjfine {f0:+.1f} ppb", flush=True)
    held = None                    # (t_ev_ns, sec, nsec): an edge waiting for its partner
    stepped = False; verify_step = None; locked = False; lost = 0; n = 0
    t_end = time.monotonic() + a.seconds if a.seconds > 0 else None
    while t_end is None or time.monotonic() < t_end:
        r, _, _ = select.select([fd], [], [], 2.0)
        if not r:
            print("  no EXTTS event in 2 s", flush=True); continue
        buf = os.read(fd.fileno(), EVENT_SZ * 16)
        for i in range(0, len(buf) - EVENT_SZ + 1, EVENT_SZ):
            sec, nsec, _r, idx, _fl, _a, _b = struct.unpack(EVENT_FMT, buf[i:i+EVENT_SZ])
            if idx != a.chan:
                continue
            t_ev = sec * 1_000_000_000 + nsec
            if held is None or abs((t_ev - held[0]) - pw) > tol:
                held = (t_ev, sec, nsec); continue                  # not (yet) a pair: hold this one, wait for the next
            _t, rsec, rnsec = held; held = None                       # held was RISING: this one is its falling edge
            ph = rnsec if rnsec < 500_000_000 else rnsec - 1_000_000_000   # PHC ahead of the pulse = positive
            if verify_step is not None:
                if abs(ph) > max(abs(verify_step) // 10, 20_000):
                    sys.exit(f"  STEP NOT CONFIRMED: stepped to remove {verify_step:+d} ns, next confirmed rising edge at "
                             f"{ph:+d} ns.  Stopping; nothing further steered.")
                print(f"  step confirmed: next rising edge at {ph:+d} ns", flush=True); verify_step = None
            if not stepped and abs(ph) > 20_000:
                moved = phc.step_ns(-ph); stepped = True; verify_step = ph; held = None
                print(f"  STEP {-ph:+d} ns (once; PHC moved {moved:+d} ns)", flush=True)
                servo.reset(phc.get_freq_ppb()); continue
            if abs(ph) > win:
                lost += 1
                print(f"  LOST: confirmed rising edge at {ph:+d} ns, beyond +-{win} ns ({lost} in a row)", flush=True)
                if log: log.write(f"{time.time():.3f},{rsec},{ph},LOST\n"); log.flush()
                if locked and lost >= a.max_lost:
                    sys.exit(f"  LOSS OF LOCK: {lost} confirmed rising edges in a row beyond +-{win} ns. Exiting non-zero.")
                continue
            stepped = True; lost = 0; locked = True
            f = servo.update(float(-ph), 1.0)                         # PHC ahead -> slow it (tm2servo's plant and sign)
            phc.set_freq_ppb(f); n += 1
            if log: log.write(f"{time.time():.3f},{rsec},{ph},{f:.1f}\n"); log.flush()
            if n % 10 == 1 or abs(ph) > 1000:
                print(f"  {n:6d}  phase {ph:+9d} ns  freq {f:+12.1f} ppb", flush=True)

if __name__ == "__main__":
    main()
