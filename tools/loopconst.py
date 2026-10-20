#!/usr/bin/env python3
"""loopconst -- phase error of the holdover replay's steering loop to a frequency STEP and a frequency RAMP.

Caleb, 2026-10-19, for the HAT oscillator spec (docs/design/hat-oscillator-spec-under-continuous-observation.md).
The loop is the one in tools/contobs_reduce/replay.py: type-2 PI at 1 Hz, zeta 0.7, kp = 2*zeta/T, ki = 1/T^2, steering
a clock whose free oscillator has fractional frequency y(t).  Printed for each loop time constant T:

  * a step dy in y      -> peak |phase error| = c_step * dy * T     (c_step ~0.46 at zeta 0.7)
  * a ramp D (1/s) in y -> steady phase error = c_ramp * D * T^2    (c_ramp = 1: ki = 1/T^2 is the acceleration constant)

Read-only arithmetic, no hardware.  Run with no arguments; it asserts both constants, so it fails loudly if the loop changes."""
import sys

def run(T, yfun, n=20000, zeta=0.7):
    kp, ki = 2 * zeta / T, 1 / T ** 2
    x = integ = 0.0; xs = []
    for t in range(n):
        integ += ki * x
        x += yfun(t) - (kp * x + integ)
        xs.append(x)
    return xs

def main():
    if len(sys.argv) > 1: print(__doc__); return
    for T in (3, 10, 30, 60, 120):
        st = run(T, lambda t: 1e-9 if t >= 100 else 0.0)
        rp = run(T, lambda t: 1e-12 * max(0, t - 100))
        c_step = max(abs(v) for v in st) / (1e-9 * T); c_ramp = abs(rp[-1]) / (1e-12 * T * T)
        print(f"T = {T:4d} s   1 ppb step: peak {c_step * T:6.2f} ns  (c_step {c_step:.2f})   "
              f"1e-12/s ramp: {c_ramp * T * T * 1e-3:7.3f} ns  (c_ramp {c_ramp:.2f})")
        assert 0.44 < c_step < 0.52 and abs(c_ramp - 1) < 0.02, (T, c_step, c_ramp)

if __name__ == "__main__":
    main()
