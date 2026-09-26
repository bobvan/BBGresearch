#!/usr/bin/env python3
"""Choosing a dongle tune safely: three documented traps, all decidable from the number alone.

Every one of these produced a confident wrong answer on this bench, and none of them errors.

1. THE DDC TRUNCATION RESIDUAL. The RTL2832's downconverter is a 22-bit register loaded by
   integer division, `n = int(f * 2**22 / xtal)`, so the achieved frequency lands on a
   **6.866455 Hz grid** at a 28.8 MHz crystal and the request is truncated, never rounded. Two
   runs at different centres therefore differ by the difference of their residuals -- measured
   as a ~110 ppb "tune dependence" before the cause was found. Derivation by Caleb from
   `rtlsdr_set_if_freq`; verified here to 4 mHz against +1.133 Hz (BBG0) and +1.120 (BBG2)
   measured between 9.984 and 10.300 MHz.
   ⚠ ESTABLISHED FOR DIRECT SAMPLING, where the DDC *is* the tuning. In tuner mode the R820T
   does the conversion and this has NOT been shown to apply -- `applies` says which.

2. THE HALF-SPACING DEGENERACY. A tune sitting exactly half a comb spacing from a line makes
   the grid fitter lock onto the MIDPOINTS: 0 lines, and it fails rather than misreads. 10.000
   MHz is 312.5 spacings of a 32 kHz comb and is unusable as a tune for that reason -- which is
   not obvious, because 10.000 MHz is also exactly where WWV's carrier is. The carrier you want
   and the centre you tune to are different numbers.

3. THE +300.664 kHz SPUR. A fixed internal spur at that baseband offset, independent of tuning.
   Parking a target beside it manufactured a stable 30 dB "signal" that was neither comb nor
   station. Never offset a target by ~0.3 MHz; ~0.7 MHz is the standing rule.
"""
XTAL_HZ = 28.8e6
DDC_BITS = 22
SPUR_HZ = 300663.93          # measured, fixed, independent of tuning
DDC_GRID = XTAL_HZ / (1 << DDC_BITS)


def ddc_residual(f_req_hz, xtal_hz=XTAL_HZ, applies=True):
    """Hz by which the achieved DDC centre falls SHORT of the request (truncation, never round).

    Subtract it to compare runs taken at different centres. `applies=False` (tuner mode) returns
    0.0 rather than a number nobody has shown to be real there."""
    if not applies:
        return 0.0
    n = int(f_req_hz * (1 << DDC_BITS) / xtal_hz)
    return f_req_hz - n * (xtal_hz / (1 << DDC_BITS))


def comb_fraction(f_hz, comb_hz):
    """Position within a comb interval, 0 = on a line, 0.5 = exactly mid-grid."""
    q = f_hz / comb_hz
    return q - int(q)


def check_tune(f_tune_hz, targets_hz, comb_hz=32000.0, direct=True, tol_hz=2000.0):
    """Return a list of problems with this tune. Empty list means it is safe.

    `targets_hz` are the signals you intend to measure at this centre."""
    bad = []
    fr = comb_fraction(f_tune_hz, comb_hz)
    if abs(fr - 0.5) < 1e-6:
        bad.append(f"tune is EXACTLY half a comb spacing ({f_tune_hz/comb_hz:.4f}) -- the grid "
                   f"fitter will lock onto midpoints and return 0 lines")
    for t in targets_hz:
        bb = t - f_tune_hz
        if abs(bb) < 50e3:
            bad.append(f"target {t/1e6:.4f} MHz sits {bb:+.0f} Hz from DC -- on the DC spike")
        # The spur is documented at POSITIVE baseband only -- "the peak appeared at
        # LO+300663.93 Hz" at two different tunes. A mirror at -300.664 kHz has never been
        # shown, so warn hard on the measured side and only note the unverified one. Warning
        # on both cries wolf at tune = target + 0.3 MHz, which is a WORKING configuration.
        if abs(bb - SPUR_HZ) < tol_hz:
            bad.append(f"target {t/1e6:.4f} MHz sits {abs(bb-SPUR_HZ):.0f} Hz from the fixed "
                       f"+300.664 kHz spur -- this manufactured a 30 dB false signal")
        elif abs(bb + SPUR_HZ) < tol_hz:
            bad.append(f"NOTE target {t/1e6:.4f} MHz is at the MIRROR of the +300.664 kHz spur; "
                       f"no mirror has been demonstrated, but an unexplained comb-dependent "
                       f"artefact was seen near here on 2026-09-22 -- treat with suspicion")
    if direct:
        r = ddc_residual(f_tune_hz)
        if r > DDC_GRID * 0.9:
            bad.append(f"DDC residual {r:.3f} Hz is near the full {DDC_GRID:.3f} Hz grid step -- "
                       f"a 1 Hz request change flips it, so this tune is fragile")
    return bad


if __name__ == "__main__":
    print(f"DDC grid at {XTAL_HZ/1e6:g} MHz: {DDC_GRID:.9f} Hz\n")
    print("verification against the measured tune dependence:")
    a, b = ddc_residual(9.984e6), ddc_residual(10.300e6)
    print(f"  9.984 MHz residual {a:.4f} Hz;  10.300 MHz residual {b:.4f} Hz")
    print(f"  predicted shift {a-b:+.4f} Hz  vs measured +1.133 (BBG0) / +1.120 (BBG2)")
    assert abs((a - b) - 1.133) < 0.01, "DDC model no longer reproduces the measurement"
    print("\ntune safety checks:")
    for tune, tgt, d in ((10.000e6, [10.000e6], True),
                         (10.300e6, [10.000e6], True),
                         (112.7e6, [112.0e6], False),
                         (112.3e6, [112.0e6], False)):
        probs = check_tune(tune, tgt, direct=d)
        print(f"  tune {tune/1e6:8.4f} target {tgt[0]/1e6:8.4f} -> "
              + ("SAFE" if not probs else "; ".join(probs)))
    print("\nSELFTEST PASSED")
