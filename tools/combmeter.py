#!/usr/bin/env python3
"""combmeter -- live comb level, for wiggling connectors while you watch.

Arm SDP1, point it at a dongle, flex one connector or cable at a time and watch the bar.
An intermittent shows up as the bar moving, which localises the fault instead of leaving
you to reseat everything and hope.

    python3 ~/tools/combmeter.py --resource "rtl=BBG0" --index 0
    python3 ~/tools/combmeter.py --index 0 --freq 10e6      # walk up once MF is steady

WHY IT REPORTS AN EXCESS AND NOT A LEVEL.  At MF the AM raster puts carriers in only 16
phase positions, so `comb_grid_db` reads tens of dB with NO comb present.  An absolute
level here is meaningless; this establishes an OFF baseline at startup and reports every
reading as an excess over it.

WHAT "PRESENT AT MF, ABSENT AT 10 MHz" DOES AND DOES NOT MEAN.  The comb envelope is 1/f,
measured, so a line at 10 MHz is intrinsically ~20.7 dB below one at 925 kHz before any
fault.  A FLAT 20 dB loss therefore produces exactly that observation.  Walk --freq up and
compare against the expected envelope printed below: excess slope is a frequency-dependent
fault, a uniform shortfall is flat loss.

THREE BUGS FIXED 2026-09-22 after first bench use, all of which mattered:
  * it passed `sdpout.py` as a bare name, so it only worked with CWD = ~/tools
  * librtlsdr writes "Allocating 16 zero-copy buffers" to the C-level stderr on every
    capture; that is suppressed, but ANYTHING ELSE it says is shown, because
    "cb transfer status: 5" is LIBUSB_TRANSFER_NO_DEVICE -- the dongle vanishing
    mid-transfer -- and is emphatically not chatter
  * it ignored `report['clean']` and used bad captures silently.  A reading taken from a
    short or forced transfer is now marked and excluded from the peak.
"""
import argparse, contextlib, os, sys, tempfile, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import require_signals as rs
import rtldirect
from radiolock import radio

SDPOUT = os.path.join(HERE, "sdpout.py")          # absolute: no CWD dependency
BENIGN = ("Allocating", "zero-copy", "Found ", "[R82XX]", "Exact sample rate",
          "Enabled direct sampling", "Sampling at")


@contextlib.contextmanager
def _c_stderr():
    """Capture the C library's stderr so benign chatter can be filtered and real
    messages cannot be. Python-level redirection does not reach libusb."""
    fd = sys.stderr.fileno()
    saved = os.dup(fd)
    tmp = tempfile.TemporaryFile(mode="w+")
    os.dup2(tmp.fileno(), fd)
    try:
        yield tmp
    finally:
        os.dup2(saved, fd); os.close(saved)


def grab(d, n):
    with _c_stderr() as cap:
        x, rep = d.capture(n)
        cap.seek(0)
        noise = [l.rstrip() for l in cap
                 if l.strip() and not any(b in l for b in BENIGN)]
    return x, rep, noise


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
    env = 20 * np.log10(a.freq / 925e3)
    print(f"tune {a.freq/1e6:.3f} MHz   comb {a.comb_hz/1000:g} kHz   {a.secs}s blocks")
    print(f"1/f envelope vs 925 kHz: {env:+.1f} dB  -- expect roughly that much less here "
          f"even with a perfect leg\n")

    bad = 0
    with radio("combmeter", what="live comb level for connector wiggling",
               resource=a.resource), radio("combmeter", what="arming SDP1", device="comb"):
        d = rtldirect.Rtl(index=a.index, rate=a.rate, freq=a.freq, direct=2)
        try:
            rs.off(dev, 1, 1, SDPOUT, True); time.sleep(1.0)
            arms = []
            for _ in range(3):
                x, rep, noise = grab(d, n)
                for l in noise: print(f"  ** {l}")
                if rep.get("clean"):
                    arms.append(rs.comb_grid_db(x, a.rate, a.comb_hz))
            if not arms:
                sys.exit("no clean capture for the OFF baseline -- check the USB link")
            base = float(np.median(arms))
            print(f"OFF baseline {base:+.2f} dB from {len(arms)}/3 clean arms -- meaningless "
                  f"alone; the excess over it is the signal\n")
            rs.arm(dev, 1, 1, a.comb_hz, SDPOUT, True); time.sleep(1.0)

            end, best = time.time() + a.minutes * 60, -99.0
            while time.time() < end:
                x, rep, noise = grab(d, n)
                for l in noise: print(f"  ** {l}")
                v = rs.comb_grid_db(x, a.rate, a.comb_hz) - base
                ok = bool(rep.get("clean"))
                if ok:
                    best = max(best, v)
                else:
                    bad += 1
                bar = "#" * max(0, min(60, int(v)))
                print(f"  {time.strftime('%H:%M:%S')}  {v:+7.2f} dB  peak {best:+6.2f}  "
                      f"{'' if ok else 'DIRTY '}|{bar}", flush=True)
        finally:
            rs.off(dev, 1, 1, SDPOUT, True)
            d.close()
            print(f"\nSDP1 left DISARMED.  dirty captures: {bad}")


if __name__ == "__main__":
    main()
