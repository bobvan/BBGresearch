#!/usr/bin/env python3
"""Calibrate and measure in ONE session, never touching `save`.

WHY: on this NanoVNA-F V3 (fw 0.5.8), `save <slot>` wedges the instrument. Reproduced
twice at 801 points -- all four standards captured cleanly, `cal done` returned ok, and
`save 1` never answered again. A power cycle is the only recovery. 801 points is far
above the firmware's default, so writing that much calibration data to flash is the
likely cause, but the cause does not matter here because **we do not need the save**.

A SOLT calibration is LIVE IN RAM as soon as `cal done` returns. `save` only persists it
across power cycles. Calibrate, then immediately sweep the DUT in the same session, and
the broken path is never exercised.

The cost is real and worth stating: the calibration does not survive unplugging the VNA,
so each measurement session begins with a fresh calibration. At ~15 s a sweep and four
standards, that is about two minutes. Cheap against an instrument that needs
power-cycling.

THE RANGE MUST NOT CHANGE between calibrating and measuring -- NanoVNA calibration binds
to its sweep range, and changing it silently substitutes interpolation for correction.
This script uses one range throughout for exactly that reason.

Usage:
    nanovna_run.py --dut hp_filter          calibrate, then sweep the DUT
    nanovna_run.py --dut hp_filter --floor  also take the S21 floor first
"""
import argparse, math, sys, time
sys.path.insert(0, "/home/bob")
sys.path.insert(0, ".")
from nanovna import NanoVNA
from nanovna_cal import ask, step, verify, POINTS
import nanovna as _n

F0, F1 = 1e6, 900e6


def sweep_to_csv(v, f0, f1, path, tag):
    t0 = time.time()
    f, s11, s21 = v.segment(f0, f1, POINTS)
    print(f"    {len(f)} points in {time.time()-t0:.1f} s")
    with open(path, "w") as fh:
        fh.write(f'# {{"tag": "{tag}", "f0": {f0:.0f}, "f1": {f1:.0f}, '
                 f'"points": {POINTS}, "t": {time.time():.0f}, '
                 f'"cal": "in-RAM SOLT, this session, not saved to flash"}}\n')
        fh.write("freq_hz,s11_db,s21_db\n")
        for fr, r, t in zip(f, s11, s21):
            rd = 20 * math.log10(abs(r)) if abs(r) > 0 else -200.0
            td = 20 * math.log10(abs(t)) if abs(t) > 0 else -200.0
            fh.write(f"{fr:.0f},{rd:.3f},{td:.3f}\n")
    print(f"    wrote {path}")
    return f, s11, s21


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port")
    ap.add_argument("--dut", default="dut", help="name for the output file")
    ap.add_argument("--floor", action="store_true",
                    help="also take an S21 floor sweep, ports open, before the DUT")
    ap.add_argument("--range", nargs=2, type=float, default=[F0, F1])
    a = ap.parse_args()
    f0, f1 = a.range

    v = NanoVNA(a.port)
    try:
        for line in v.identify()["info"].split("\n"):
            print(f"    {line}")
        print(f"\n  RANGE {f0/1e6:.3f} - {f1/1e6:.1f} MHz, {POINTS} points")
        print("  Calibration stays in RAM -- 'save' wedges this instrument, so it is")
        print("  never issued. The cal is good until the VNA is unplugged.\n")

        v.cmd(f"sweep {int(f0)} {int(f1)} {POINTS}", settle=0.3, required=True)
        time.sleep(1.0)
        print(f"    device reports: {v.cmd('sweep', required=True)}")
        v.cmd("cal reset", settle=0.3, required=True)
        time.sleep(0.5)

        step(v, "open",  "OPEN standard on PORT 1", f0, f1)
        step(v, "short", "SHORT standard on PORT 1", f0, f1)
        step(v, "load",  "50 ohm LOAD on PORT 1", f0, f1)
        step(v, "thru",  "PORT 1 to PORT 2 with the THRU", f0, f1,
             "without this, S21 is uncorrected -- and S21 is the measurement")

        print("\n    applying 'cal done' ...", end="", flush=True)
        v.cmd("cal done", settle=0.3, required=True)
        time.sleep(1.0)
        st = v.cmd("cal", required=True).strip()
        print(f" ok   cal state: {st!r}")
        if "cal'ed" not in st:
            sys.exit(f"  !! cal state reads {st!r} -- calibration did not take")
        print("    NOT saving to flash, deliberately.")

        if not verify(v, f0, f1):
            print("\n  Calibration failed verification. Not measuring against it.")
            sys.exit(1)

        if a.floor:
            print("\n  " + "=" * 66)
            ask("  FLOOR: disconnect BOTH ports, leave them open, then press Enter ")
            sweep_to_csv(v, f0, f1, f"{a.dut}_floor.csv", "floor")

        print("\n  " + "=" * 66)
        ask(f"  DUT: connect the FILTER between port 1 and port 2, then press Enter ")
        sweep_to_csv(v, f0, f1, f"{a.dut}.csv", a.dut)

        print("\n  Analyse with:")
        print(f"    python3 nanovna.py --analyse {a.dut}.csv" +
              (f" --floor-file {a.dut}_floor.csv" if a.floor else ""))
    except _n.NanoVNA.Unresponsive as e:
        print(f"\n  !! {e}")
        print("  Power-cycle the NanoVNA and start again. Nothing was written to flash.")
        sys.exit(2)
    finally:
        v.close()


if __name__ == "__main__":
    main()
