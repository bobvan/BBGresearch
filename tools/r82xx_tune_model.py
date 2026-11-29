#!/usr/bin/env python3
"""r82xx_tune_model -- the tune error an RTL-SDR with an R820T/R828D tuner should show, from the driver's own arithmetic
(osmocom rtl-sdr v2.0.2, the version Debian ships on our hosts as librtlsdr0 2.0.2-2), against what we measured.

Read from the source 2026-11-15 (Caleb, at Bob's request, after finding O. Jowett's 2014 osmocom-sdr thread "Patch: Improve
R820T tuner precision"):
  * Jowett's fix IS in v2.0.2: r82xx_set_pll() works in Hz and rounds to nearest,
        vco_div = (pll_ref + 65536*vco_freq) / (2*pll_ref),  nint = vco_div/65536,  sdm = vco_div%65536
    so the LO lands on a grid of 2*xtal/65536/mix_div (219.7 Hz at mix_div 4, 13.7 Hz at mix_div 64).  kHz rounding is
    used only to choose mix_div.
  * The LO residual is NOT compensated in the RTL2832's IF (Jowett's "finetune-with-if" idea is not in this version).
  * The RTL2832's DDC is set to the tuner's IF, truncated toward zero on the xtal/2^22 grid (6.87 Hz), as in direct sampling.
  * WHICH IF: rtlsdr_set_sample_rate() calls the tuner's set_bw, which at 2.048 MS/s sets IF 1.625 MHz; but
    rtlsdr_set_direct_sampling(dev, 0) re-runs the tuner's init and sets BOTH the tuner and the DDC back to 3.57 MHz.
    tools/rtldirect.py calls set_sample_rate, THEN set_direct_sampling, THEN set_center_freq, so its IF is 3.57 MHz.
    A program that calls them in another order gets 1.625 MHz.  Not verified for bbgld's pn511 worker.

The spectrum is inverted (high-side LO), so a carrier at f appears at  f - (LO_err - DDC_err):  apparent = -(center error).

HOW THE MEASURED VALUES WERE GOT (so that they are not read as harmonic-fit intercepts): at 30.048 MHz, where the comb's
lines are its true harmonics, the value IS the harmonic-fit intercept net of fc*eps.  At the three UHF tunes it is NOT:
above HF the fit's intercept carries the generator's sideband displacement and is not used.  There the value is a
television pilot's offset on the dongle, corrected for the dongle's sample rate by the comb's SLOPE only, minus the same
pilot's offset measured by the X310 on a GNSS reference (the page's section 'Intercept versus tune', 2026-10-29): a tune
error from a carrier of known frequency, not from the comb.

MEASURED intercepts (docs/measurements/2026-10-28-ch19-pilot-common-view-two-receivers-comb-corrected.md) against this
model at IF 3.57 MHz leave the SAME residual at all three UHF tunes (about -60 Hz, mix_div 4) and -3.4 Hz at 30.048 MHz
(mix_div 64): a fixed offset of about -220 to -240 Hz at the VCO, about a quarter of the synthesizer's smallest step
(878.9 Hz), divided by mix_div.  HYPOTHESIS [D], four points, two mix_div values; a tune at mix_div 8, 16 or 32 tests it.
"""
X = 28_800_000


def pll(lo, xtal=X):
    """(LO actual - requested in Hz, mix_div, LO step in Hz) per r82xx_set_pll."""
    khz = (lo + 500) // 1000; md = 2
    while md <= 64:
        if 1_770_000 <= khz * md < 3_540_000: break
        md *= 2
    div = (xtal + 65536 * lo * md) // (2 * xtal)
    return div * 2 * xtal / 65536 / md - lo, md, 2 * xtal / 65536 / md


def ddc(if_hz, xtal=X):
    """DDC actual - requested in Hz per rtlsdr_set_if_freq (truncation toward zero)."""
    return int(if_hz * 2 ** 22 / xtal) * xtal / 2 ** 22 - if_hz


def apparent(f, if_hz=3_570_000):
    """Predicted apparent offset of a carrier at exactly f, in Hz, and the mix_div."""
    d, md, _ = pll(f + if_hz)
    return -(d - ddc(if_hz)), md


MEASURED = [("30.048 MHz HF epochs", 30_048_000, -9.06), ("ch19 fc 500.809 MHz", 500_809_441, -92.8),
            ("ch24 fc 530.809 MHz", 530_809_441, -20.0), ("ch33 fc 584.809 MHz", 584_809_441, -20.5)]

if __name__ == "__main__":
    assert abs(pll(33_618_000)[0] + 0.73) < 0.01 and abs(ddc(3_570_000) + 6.409) < 0.001      # the two terms at 30.048 MHz
    for if_hz in (3_570_000, 1_625_000):
        print(f"IF {if_hz/1e6:.3f} MHz   (DDC {ddc(if_hz):+.2f} Hz)")
        print(f"  {'tune':22s} {'mix_div':>7s} {'model':>8s} {'measured':>9s} {'residual':>9s} {'x mix_div (at VCO)':>19s}")
        for name, f, m in MEASURED:
            a, md = apparent(f, if_hz)
            print(f"  {name:22s} {md:7d} {a:+8.2f} {m:+9.2f} {m - a:+9.2f} {(m - a) * md:+19.0f}")
