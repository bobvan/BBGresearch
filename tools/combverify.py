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

Usage:  combverify.py <file.npy> [--rate 2.4e6] [--declared 32000]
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
    others = [s for c, s in rows if c != declared and np.isfinite(s)]
    ok = (best[0] == declared) and (dec - max(others) >= margin if others else True)
    return rows, best, dec, ok


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("npy"); ap.add_argument("--rate", type=float, default=2.4e6)
    ap.add_argument("--declared", type=float, default=32000.0)
    A = ap.parse_args()
    x = np.load(A.npy)
    rows, best, dec, ok = verify(x, A.rate, A.declared)
    for c, s in rows:
        tag = "  <- DECLARED" if c == A.declared else ""
        print(f"  {c/1000:8.2f} kHz  {s:+7.2f} dB{tag}")
    print(f"\n  best = {best[0]/1000:g} kHz at {best[1]:+.2f} dB; declared "
          f"{A.declared/1000:g} kHz at {dec:+.2f} dB")
    if not ok:
        sys.exit("  VERDICT: the RF does NOT confirm the declared comb frequency")
    print("  VERDICT: RF confirms the declared comb frequency")
