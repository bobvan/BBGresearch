#!/usr/bin/env python3
"""Verify the comb's frequency FROM THE RF, not from the invocation that was supposed to set it.

WHY THIS EXISTS.  A constant like `COMB = 32000` in a script is a claim about hardware state,
and nothing in our tooling checked the claim against the pin.  Measured 2026-09-20: the comb
was not armed at all (SDP1 read function NONE), and the analysis did not error -- it fitted
ATSC payload structure and returned spacings of 28.0-29.9 kHz against a declared 32.0.
**An unarmed comb is silent in the direction that produces a number.**  A journal records the
invocation, not the outcome, and a PEROUT period cannot be read back from the part, so neither
of those settles it either.  The RF can.

THE METHOD (Caleb's, generalised).  Score the capture against RIVAL grids by folding at each
candidate spacing.  The true comb wins outright, and the losers score exactly what a comb at
the true spacing produces on their grid -- a submultiple scores partially (it sees every Nth
line), a supermultiple scores nothing.  That pattern is itself confirmation, so the test does
not rest on one number.

It works below the noise floor where peak-finding fails, because folding sums every harmonic:
on the run this was written for, individual lines did not clear their local floor (2-4 of 75
passed a +13 dB prominence test) while the fold showed the comb at +35 dB.

FIRST REAL USE, 2026-09-20, and it returned a negative I did not want.  On four snapshots
from a live ch22 run with SDP1 confirmed armed at 32 kHz, the raw on-grid/mid-grid ratio read
+29 to +33 dB -- which I had already reported as "the comb is there at +35 dB".  After notching
the eight strongest carriers it fell to **+1.6 to +2.6 dB**.  The signal was the ATSC pilot and
a few other carriers, each landing in one phase bin of every candidate fold.  An armed pin is
not a comb in the RF path, and a fold peak is not a comb either.

VERDICT RULE, CORRECTED 2027-01-01 (Caleb; found by Survey on LonSky, 55.020 MHz, where a healthy
comb read 8 k +32.26, 16 k +32.23, 32 k +32.24 and the tool said NOT confirmed).  The rule was
"the declared spacing beats EVERY rival by 6 dB".  Since the fixed phase-bin count went in (the
same commit that wrote that rule) it could NOT PASS ON ANY REAL COMB, at any tune: on a grid that
DIVIDES the declared spacing the comb's lines fall in one phase of every 2nd or 4th period, so the
peak halves or quarters, and each of the fixed NB phase bins sums half or a quarter as many FFT
bins, so the median falls by the same factor.  Peak over median is identical BY CONSTRUCTION.
"A submultiple scores partially" (above) was true of the statistic before the fixed count and is
false of this one.  tools/combprove.py found the tie on 2026-10-04 and carried its own rule; this
file kept the dead one for three months -- a safeguard that could never fire in the PASS direction.

What the statistic does separate, and the rule now used (see `verdict`):
  * a rival that neither divides the declared spacing nor is a multiple of it spreads the comb's
    lines over many phases and scores far below (25 phases for 12.5/25/50/100 k against 32 k:
    14 dB in the limit, 11-13 dB measured).  REQUIRED: declared beats every such rival by `margin`.
    A lone carrier, or no comb, scores every grid alike and fails here.
  * a comb FINER than declared (truth 16 k or 8 k, declared 32 k) scores about 3 dB higher per
    octave on its own grid than on the declared one.  REQUIRED: no divisor beats the declared
    spacing by more than DIV_TOL.
  * NOT separable here: a comb whose spacing is an integer MULTIPLE of the declared one (the
    odd-only 64 kHz grid a 32 kHz square wave gives at HF scores like the 32 kHz comb).  So the
    verdict reads "the declared spacing or an integer multiple of it".

Usage:  combverify.py <file.npy> [--rate 2.4e6] [--declared 32000]
        combverify.py --selftest
"""
import sys, argparse, numpy as np

CANDIDATES = (8000.0, 12500.0, 16000.0, 25000.0, 32000.0, 50000.0, 64000.0, 100000.0)


NB = 2048          # fixed phase-bin count -- see below


def score(Pw, rate, n, spacing):
    """Fold at `spacing` and return peak-over-median in dB, on a FIXED phase-bin count.

    The fixed count is the whole trick.  Folding at a wider spacing gives more phase bins,
    and the maximum of more noise samples is larger by chance, so a raw peak-over-median
    rises monotonically with candidate spacing and ranks the widest rival first whatever the
    data says.  Measured on a real snapshot before this was fixed: 8 kHz +26.05 dB rising
    smoothly to 100 kHz +37.08 dB, declaring 100 kHz the winner on a verified 32 kHz comb.
    Binning every candidate down to the same NB phases removes the multiple-comparisons
    advantage and leaves only the structure.
    """
    binhz = rate / n
    spb = int(round(spacing / binhz))
    per = n // spb
    if per < 8 or spb < 64:
        return float("nan")
    f = Pw[:per * spb].reshape(per, spb).mean(axis=0)
    nb = min(NB, spb)
    g = (spb // nb) * nb
    f = f[:g].reshape(nb, g // nb).sum(axis=1)     # narrow line stays inside one phase bin
    return float(10.0 * np.log10(f.max() / np.median(f) + 1e-30))


def verify(x, rate, declared, margin=6.0):
    n = 1 << int(np.floor(np.log2(x.size)))
    # Make the declared spacing an exact integer number of bins, so the fold needs no
    # interpolation and the declared candidate is not handicapped relative to its rivals.
    per0 = int(round(rate / declared))
    spb0 = 1 << int(np.floor(np.log2(x.size / per0)))
    n = per0 * spb0
    X = np.fft.fft(x[:n] * np.hanning(n))
    Pw = X.real.astype(np.float64) ** 2 + X.imag.astype(np.float64) ** 2

    # NOTCH THE DOMINANT SINGLE CARRIERS FIRST, or the test measures them instead.
    # A comb is MANY lines; one strong carrier is ONE line, and one line lands in a single
    # phase bin of EVERY candidate fold whatever its spacing. So an un-notched strong carrier
    # scores every rival alike and the test cannot discriminate. Measured on a real snapshot:
    # with the ATSC pilot left in, 8/12.5/16/32/64/100 kHz all scored 25.0-25.5 dB and the
    # ranking was noise. Removing the top few peaks cannot hurt a real comb -- it loses a
    # handful of ~75 lines -- but it removes exactly what confounds the statistic.
    for _ in range(8):
        k = int(np.argmax(Pw))
        w = max(int(20e3 / (rate / n)), 8)
        Pw[(np.arange(k - w, k + w + 1)) % n] = np.median(Pw)

    rows = [(c, score(Pw, rate, n, c)) for c in sorted(set(CANDIDATES) | {declared})]
    best = max((r for r in rows if np.isfinite(r[1])), key=lambda r: r[1])
    dec = dict(rows)[declared]
    ok, _why = verdict(rows, declared, margin)
    return rows, best, dec, ok


DIV_TOL = 1.5      # dB a divisor grid may score above the declared one (a comb one octave finer gives ~2.9)


def _ratio_is_whole(a, b):
    lo, hi = sorted((a, b)); return abs(hi / lo - round(hi / lo)) < 1e-9


def verdict(rows, declared, margin=6.0):
    """(ok, why) from the fold table.  See VERDICT RULE in the module docstring."""
    fin = {c: s for c, s in rows if np.isfinite(s)}
    if declared not in fin:
        return False, "the declared spacing could not be scored"
    dec = fin[declared]
    unrelated = {c: s for c, s in fin.items() if c != declared and not _ratio_is_whole(c, declared)}
    divisors = {c: s for c, s in fin.items() if c < declared and _ratio_is_whole(c, declared)}
    if not unrelated:
        return False, "no unrelated rival grid to score against"
    c, s = max(unrelated.items(), key=lambda kv: kv[1])
    if dec - s < margin:
        return False, f"declared is only {dec - s:+.2f} dB over the unrelated rival {c/1e3:g} k (need {margin:g}): a carrier, or no comb"
    if divisors:
        c, s = max(divisors.items(), key=lambda kv: kv[1])
        if s - dec > DIV_TOL:
            return False, f"the divisor grid {c/1e3:g} k scores {s - dec:+.2f} dB over declared (limit {DIV_TOL:g}): the comb is finer than declared"
    return True, "declared spacing or an integer multiple of it"


def selftest():
    """Every branch of `verdict` on a case built for it, and the two that must PASS must pass."""
    rng = np.random.default_rng(1); fs = 2.4e6; n = 75 * (1 << 16); t = np.arange(n) / fs

    def cap(lines):
        x = (rng.standard_normal(n) + 1j * rng.standard_normal(n)).astype(np.complex64)
        for f, a in lines:
            x += (a * np.exp(2j * np.pi * (f * t + rng.random()))).astype(np.complex64)
        return x

    def grid(sp, amp, off=12e3):
        return [(k * sp + off, amp) for k in range(-int(1.15e6 // sp), int(1.15e6 // sp) + 1)]

    cases = [
        ("32 k comb, both parities, declared 32 k", [(f, a * (1.17 if i % 2 else 0.85)) for i, (f, a) in enumerate(grid(32e3, 0.03))], 32e3, True),
        ("odd-only (64 k spacing), declared 32 k", grid(64e3, 0.04), 32e3, True),
        ("8 k comb, declared 32 k", grid(8e3, 0.015), 32e3, False),
        ("16 k comb, declared 32 k", grid(16e3, 0.02), 32e3, False),
        ("32 k comb, declared 25 k", grid(32e3, 0.03), 25e3, False),
        ("noise and three carriers, no comb", [(-417e3, 0.5), (103e3, 0.3), (777e3, 0.2)], 32e3, False),
        ("twelve carriers, no comb (the notch takes 8)", [(f, 0.3) for f in np.linspace(-1.05e6, 1.03e6, 12) + 1234.0], 32e3, False),
    ]
    bad = 0
    for name, lines, declared, want in cases:
        rows, best, dec, ok = verify(cap(lines), fs, declared)
        _, why = verdict(rows, declared)
        flag = "ok  " if ok == want else "FAIL"; bad += ok != want
        print(f"  {flag} {name}: " + " ".join(f"{c/1e3:g}k {s:+.1f}" for c, s in rows) + f" -> {'CONFIRMED' if ok else 'NOT'} ({why})")
    # the record that exposed the dead rule (Survey, LonSky rtl-BBG1, 55.020 MHz, 2027-01-01 18:50Z)
    lonsky = [(8e3, 32.26), (12.5e3, 20.65), (16e3, 32.23), (25e3, 20.73), (32e3, 32.24), (50e3, 20.74), (64e3, 30.39), (100e3, 21.26)]
    ok, why = verdict(lonsky, 32e3); bad += not ok
    print(f"  {'ok  ' if ok else 'FAIL'} the LonSky 2027-01-01 table -> {'CONFIRMED' if ok else 'NOT'} ({why})")
    if bad:
        sys.exit(f"  SELFTEST FAILED: {bad} case(s)")
    print("  selftest passed")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("npy", nargs="?"); ap.add_argument("--rate", type=float, default=2.4e6)
    ap.add_argument("--declared", type=float, default=32000.0)
    ap.add_argument("--selftest", action="store_true")
    A = ap.parse_args()
    if A.selftest:
        selftest(); sys.exit(0)
    if not A.npy:
        ap.error("give a .npy capture, or --selftest")
    x = np.load(A.npy)
    rows, best, dec, ok = verify(x, A.rate, A.declared)
    for c, s in rows:
        tag = "  <- DECLARED" if c == A.declared else ""
        print(f"  {c/1000:8.2f} kHz  {s:+7.2f} dB{tag}")
    print(f"\n  best = {best[0]/1000:g} kHz at {best[1]:+.2f} dB; declared "
          f"{A.declared/1000:g} kHz at {dec:+.2f} dB")
    _, why = verdict(rows, A.declared)
    if not ok:
        sys.exit(f"  VERDICT: the RF does NOT confirm the declared comb frequency: {why}")
    print(f"  VERDICT: RF confirms the comb at the {why}")
