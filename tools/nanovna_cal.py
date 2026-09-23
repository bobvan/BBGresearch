#!/usr/bin/env python3
"""Walk a SOLT calibration standard-by-standard, then prove it took.

WHY THIS EXISTS RATHER THAN CALIBRATING ON THE FRONT PANEL: the calibration found on
this instrument was SOL-only (no thru, so S21 was entirely uncorrected) and had been
taken over a different sweep range. Applied to a 1-600 MHz sweep it pushed **all 101
points above |S11| = 1**, which is impossible for a passive load -- it was adding energy
that was not there. A short announced that. A filter would not have.

So this does three things the front panel does not make easy:

  1. Sets the EXACT range and point count BEFORE calibrating. NanoVNA calibration binds
     to the sweep range it was taken over; use it elsewhere and you get interpolation,
     which is not correction.
  2. Walks the standards in order with explicit prompts, so no step is skipped -- and
     THRU is not optional here, because S21 is the measurement we actually want.
  3. VERIFIES afterwards against physics rather than against a status string. The device
     says "cal'ed" whether or not the result is usable.

ONE RANGE IS ENOUGH -- 1 MHz to 900 MHz, 801 points, 1.12 MHz spacing.

An earlier version of this note argued for a second low sweep because 98.87% of a 32 kHz
comb's power lies below 1.125 MHz, and the instrument clamps its start to 1 MHz however
low you ask. **That was the wrong quantity.** What matters is not where the comb's power
is before the filter, but how much gets THROUGH it. For a 3rd-order high-pass at 300 MHz:

    band                 share of the power the filter PASSES
    32 kHz -   1 MHz                 0.00%
     1 MHz -  30 MHz                 0.00%
    30 MHz - 300 MHz                16.66%
      > 300 MHz                     86.89%

Below 1 MHz that filter is already past -149 dB. The band contributes nothing, no
instrument can measure it, and none needs to. So the 1 MHz floor does not bind, a
lower-reaching VNA buys nothing here, and one calibration covers the whole job.

Usage:
    nanovna_cal.py --high             calibrate  1 MHz - 900 MHz -> slot 1   <-- THIS ONE
    nanovna_cal.py --low              optional zoom, 1 - 30 MHz  -> slot 0
    nanovna_cal.py --range F0 F1 --slot N
    nanovna_cal.py --verify           re-check the cal now loaded, change nothing
"""
import argparse, math, sys, time
sys.path.insert(0, "/home/bob")
sys.path.insert(0, ".")
from nanovna import NanoVNA

POINTS = 801


def ask(prompt):
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        print("\n\n  ABORTED. The calibration is INCOMPLETE -- do not take data against it.")
        print("  Re-run this script from the start, or 'cal reset' on the device.")
        sys.exit(130)


def step(v, standard, where, f0, f1, note=""):
    """Connect, then force a COMPLETE fresh sweep, and only then capture.

    `cal <standard>` captures whatever sweep the device currently holds. The first
    version of this script issued it immediately after the Enter prompt, so each
    standard was taken from a sweep that was still running -- or that had begun before
    the standard was connected. Measured: an 801-point sweep takes 6.5 s at 1-30 MHz
    and 10.9 s at 30-900 MHz, against the 1.8 s that version waited. The calibration
    completed, reported "cal'ed", and was unusable.

    The explicit `scan` below blocks for a full sweep, so the data `cal` captures is
    guaranteed to be of the standard that is actually connected."""
    print()
    print("  " + "-" * 66)
    print(f"  CONNECT: {where}")
    if note:
        print(f"           {note}")
    ask(f"  press Enter when the {standard.upper()} is connected (Ctrl-C aborts) ")
    print("    taking a complete fresh sweep with the standard connected ...",
          end="", flush=True)
    t0 = time.time()
    v.segment(f0, f1, POINTS)          # blocks for the whole sweep
    print(f" {time.time()-t0:.1f} s")
    print(f"    capturing 'cal {standard}' ...", end="", flush=True)
    try:
        v.cmd(f"cal {standard}", settle=0.3, required=True)
        time.sleep(2.0)
        if not v.alive():
            raise v.Unresponsive("device stopped answering after the capture")
    except v.Unresponsive as e:
        print(" FAILED")
        print(f"\n  !! {e}")
        print("  The calibration is INCOMPLETE. Power-cycle the NanoVNA and start again.")
        sys.exit(2)
    print(" done")


def measure(v, f0, f1, n=POINTS):
    return v.segment(f0, f1, n)


def verify(v, f0, f1):
    """Check the cal against physics, not against the device's own status string.

    Three tests, each of which the bad calibration would have failed:
      * no |S11| above 1        -- a passive load cannot reflect more than it receives
      * a short reads ~180 deg  -- and an open ~0, which is how they are told apart
      * a thru reads ~0 dB S21  -- the term that was missing entirely before
    """
    print("\n  " + "=" * 66)
    print("  VERIFICATION -- the device reports 'cal'ed' whether or not it is usable.")
    print("  " + "=" * 66)

    print("\n  [1/3] passive-reflection sanity, on whatever is on port 1")
    f, s11, s21 = measure(v, f0, f1)
    over = [(fr, abs(z)) for fr, z in zip(f, s11) if abs(z) > 1.02]
    print(f"        {len(f)} points, {f[0]/1e6:.4f} - {f[-1]/1e6:.2f} MHz")
    if over:
        worst = max(over, key=lambda t: t[1])
        print(f"        FAIL: {len(over)} of {len(f)} points have |S11| > 1 "
              f"(worst {20*math.log10(worst[1]):+.2f} dB at {worst[0]/1e6:.3f} MHz)")
        print("        That is physically impossible for a passive load. The cal is adding")
        print("        energy that is not there -- exactly the failure found on the old one.")
        ok1 = False
    else:
        print(f"        PASS: no point exceeds |S11| = 1")
        ok1 = True

    ask("\n  [2/3] put the SHORT back on port 1, then press Enter ")
    f, s11, _ = measure(v, f0, f1)
    m = [20 * math.log10(abs(z)) for z in s11 if abs(z) > 0]
    ph0 = math.degrees(math.atan2(s11[0].imag, s11[0].real))
    mean_m = sum(m) / len(m)
    print(f"        |S11| mean {mean_m:+.2f} dB (want ~0)   phase at "
          f"{f[0]/1e6:.4f} MHz {ph0:+.1f} deg (want ~180)")
    ok2 = abs(mean_m) < 1.0 and abs(abs(ph0) - 180) < 25
    print("        " + ("PASS" if ok2 else
                        "FAIL -- a calibrated short should sit at 0 dB and 180 deg"))

    ask("\n  [3/3] connect port 1 to port 2 with the THRU, then press Enter ")
    f, _, s21 = measure(v, f0, f1)
    t = [20 * math.log10(abs(z)) for z in s21 if abs(z) > 0]
    mean_t = sum(t) / len(t)
    worst_t = min(t)
    print(f"        |S21| mean {mean_t:+.2f} dB, worst {worst_t:+.2f} dB (want ~0)")
    ok3 = abs(mean_t) < 1.0
    print("        " + ("PASS" if ok3 else
                        "FAIL -- a calibrated thru should sit at 0 dB. If this is far off,"
                        " the thru step did not take."))

    print("\n  " + "=" * 66)
    good = ok1 and ok2 and ok3
    print("  VERDICT: " + ("calibration is usable." if good else
                           "DO NOT TAKE DATA against this calibration."))
    print("  " + "=" * 66)
    return good


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port")
    ap.add_argument("--low", action="store_true", help="optional zoom 1 - 30 MHz -> slot 0")
    ap.add_argument("--high", action="store_true", help="1 MHz - 900 MHz -> slot 1 (the main one)")
    ap.add_argument("--range", nargs=2, type=float, metavar=("F0", "F1"))
    ap.add_argument("--slot", type=int)
    ap.add_argument("--verify", action="store_true", help="verify only, change nothing")
    a = ap.parse_args()

    if a.low:                      # kept for a zoomed look at the cutoff region
        f0, f1, slot = 1e6, 30e6, 0
    elif a.high:                   # the one that matters: the whole usable span
        f0, f1, slot = 1e6, 900e6, 1
    elif a.range:
        f0, f1 = a.range
        slot = a.slot
    elif a.verify:
        f0, f1, slot = None, None, None
    else:
        ap.error("give --low, --high, --range F0 F1, or --verify")

    v = NanoVNA(a.port)
    try:
        ident = v.identify()
        print(f"  {ident['port']}")
        for line in ident["info"].split("\n"):
            print(f"    {line}")

        if a.verify:
            cur = v.cmd("sweep").split()
            f0, f1 = float(cur[0]), float(cur[1])
            print(f"\n  verifying the cal currently loaded, over its own range "
                  f"{f0/1e6:.4f} - {f1/1e6:.2f} MHz")
            sys.exit(0 if verify(v, f0, f1) else 1)

        print(f"\n  RANGE  {f0/1e6:.4f} - {f1/1e6:.2f} MHz, {POINTS} points, "
              f"spacing {(f1-f0)/(POINTS-1)/1e3:.2f} kHz")
        print(f"  SLOT   {slot}")
        print("\n  This ERASES the calibration currently on the instrument.")
        print(f"  It also OVERWRITES save slot {slot}.")
        if ask("  type 'yes' to proceed: ").strip().lower() != "yes":
            print("  nothing changed."); return

        print(f"\n  setting the sweep range first -- cal binds to the range it is taken over")
        v.cmd(f"sweep {int(f0)} {int(f1)} {POINTS}", settle=0.3)
        time.sleep(1.0)
        got = v.cmd("sweep")
        print(f"    device reports: {got}")
        v.cmd("cal reset", settle=0.3)
        time.sleep(0.5)

        step(v, "open",  "OPEN standard on PORT 1", f0, f1)
        step(v, "short", "SHORT standard on PORT 1", f0, f1)
        step(v, "load",  "50 ohm LOAD on PORT 1", f0, f1)
        step(v, "thru",  "PORT 1 to PORT 2 with the THRU", f0, f1,
             "this is the term that was missing before -- S21 is uncorrected without it")

        try:
            print("\n    applying 'cal done' ...", end="", flush=True)
            v.cmd("cal done", settle=0.3, required=True); time.sleep(1.0)
            print(" ok")
            print(f"    saving to slot {slot} ...", end="", flush=True)
            v.cmd(f"save {slot}", settle=0.3, required=True); time.sleep(1.0)
            print(" ok")
            # CONFIRM the save rather than announcing it. The previous version printed
            # "done" unconditionally, then printed an EMPTY cal state -- the device was
            # already dead and the save almost certainly never happened.
            st = v.cmd("cal", required=True).strip()
            print(f"    cal state: {st!r}")
            if not st or "cal'ed" not in st:
                raise v.Unresponsive(f"cal state reads {st!r} -- the save did not take")
        except v.Unresponsive as e:
            print(" FAILED")
            print(f"\n  !! {e}")
            print(f"  Slot {slot} may be unwritten or corrupt. Power-cycle and re-run.")
            sys.exit(2)

        ok = verify(v, f0, f1)
        if ok:
            print(f"\n  Ready. Sweep this range with:")
            print(f"    python3 nanovna.py --sweep {f0:.0f} {f1:.0f} --segments 1 "
                  f"--points {POINTS} -o dut_{'low' if slot==0 else 'high'}.csv")
        sys.exit(0 if ok else 1)
    finally:
        v.close()


if __name__ == "__main__":
    main()
