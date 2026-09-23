#!/usr/bin/env python3
"""Measure the receiver's frequency-scale error from the comb, to de-embed its own oscillator.

WHY THIS EXISTS.  Every stability figure from a free-running dongle carries that dongle's TCXO,
and cannot be separated from the transmitter afterwards.  The comb is GNSS-disciplined, so its
line SPACING is known truth: measuring the apparent spacing gives the receiver's scale error
directly, and the same capture carries both, so nothing can drift between them.

SIGN, because getting it backwards DOUBLES the error instead of removing it and looks entirely
plausible: a crystal error eps puts the LO at LO_req*(1+eps) and the rate at R_req*(1+eps), so a
signal at true RF f lands at apparent baseband b = f/(1+eps) - LO_req, and the comb's 32 kHz
spacing appears as 32000/(1+eps).  Hence (1+eps) = COMB/measured_spacing and
f_true = (LO_req + b) * scale.

⚠ THAT RECIPE IS INCOMPLETE -- CORRECTED 2026-09-23.  It is right about the SCALE and wrong
about the LO, and the omission is frequency-dependent, which is the dangerous part.  The
RTL2832's DDC register is 22 bits, loaded by INTEGER DIVISION from the nominal request, so the
achieved centre is TRUNCATED onto a 6.866455 Hz grid:

    n = int(f_req * 2**22 / xtal)   ->   LO_actual = (f_req - d) * (1+eps)
    hence  f_true = (LO_req - d + b) * scale,  not (LO_req + b) * scale

The omitted term is the truncation residual `d`, up to a full grid step.  As a fraction of the
reading it is **largest at LOW frequency** -- 2441 ppb at a 2.5 MHz tune, 1068 at 5 MHz, 148 at
10.3 MHz -- so it does NOT cancel in a cross-band comparison, which is precisely what this
ledger's band rankings and the time-station availability map are.  **Use `correct()` below.**

Mechanism derived by Caleb from `rtlsdr_set_if_freq` and confirmed against a measured +1.133 Hz
(BBG0) / +1.120 Hz (BBG2) shift between 9.984 and 10.300 MHz; the same omission accounted for a
"+280 ppb unexplained residual" that has since been withdrawn.  **Where a comb FIT is available,
prefer its intercept** -- that measures LO_actual rather than modelling it, and so also absorbs
any LO error the truncation model does not predict.

ONLY THE SPACING IS USED, never the grid phase.  The comb's PM sidebands sit at k*f_m and
displace every line by the SAME amount, so they enter the fitted intercept and cancel out of the
slope.  A frequency de-embedding off the slope is immune to them; an epoch claim off the phase
is not -- and before 2026-09-21 the comb's rising edges were 15,625 ns off the second anyway.

⚠ FALSIFIED OUT OF RANGE 2026-09-21. The T^-1.69 law below is EARNED OVER 0.032-0.256 s AND
DOES NOT EXTRAPOLATE. Pre-registered prediction sd(A-B) = 0.0021 ppm at T = 1.748 s; Caleb
measured 0.0075, with reference wander independently bounded at <= 2.85 ppb so it is the
estimator. Two things came out of the post-mortem:

  * THE LAW WAS PHYSICALLY SOUND INSIDE ITS RANGE. Line count grows as T^+0.217 (40 -> 63 of
    ~75), contributing T^-0.109, leaving per-line precision at T^-1.585 against a single-tone
    CRB of -1.5. So it was integration plus line recruitment in the proportions predicted.
    Lines reach 75 at T ~ 0.45 s, which is the knee, and it sits between the fitted range and
    where the prediction failed.
  * BUT IT IS A FLOOR, NOT A SLOPE CHANGE. Extrapolating the 0.256 s anchor under WHITE noise
    -- the slowest improvement any estimator can have -- still predicts 2.98 ppb against 5.31
    measured. Nothing that is still improving can do that. The estimator stops improving
    somewhere below 1.75 s.

⚠ AND THE ANCHOR ITSELF MAY BE OPTIMISTIC. Those figures come from consecutive segments inside
ONE capture. Anything common to a capture but varying between them -- LO settle, tuner gain
state, a DC/IQ transient -- cancels in within-capture scatter and does not cancel in use. Until
two SEPARATE captures are differenced, treat every number here as a LOWER BOUND on the error.

PRECISION SCALES AS T^-1.69 OVER 0.032-0.256 s ONLY.  Measured on non-overlapping segments inside one
capture, so real drift cannot inflate it: sd 1.2496 ppm at 0.032 s, 0.4668 at 0.064, 0.1236 at
0.128, 0.0389 at 0.256.  Far steeper than white because two effects compound -- longer coherent
integration sharpens each line, AND more lines clear the threshold (40 -> 63 across that span).

⚠ **DO NOT QUOTE A METHOD FLOOR FROM A RUN WHOSE REFERENCE WAS MOVING.**  Across the 24
overnight snapshots the scale scattered by 0.088 ppm, and I reported that as the method's
precision.  It is ~7x the estimator's own noise at the same capture length (~0.012 ppm
extrapolated).  The difference was the COMB side wandering: ts2phc's frequency corrections
were alternating between -7,209 and -4,274,949 ppb that night.  An estimator noise floor and a
wandering reference scale DIFFERENTLY with capture length, which is how it was caught --
asking how the number scales, not waiting to be contradicted.  The floor is still unmeasured.

⚠ THIS FAILED THREE TIMES BEFORE, AGAINST A COMB THAT WAS NOT THERE.  Earlier versions returned
+285 ppm, then -5.9 ppm, then noise, on data where a +13 dB prominence test found 2-4 lines of
75 -- because the injector was padded 30 dB and the comb never reached the receiver.  With the
pad at 13 dB and the comb PROVED by toggle, 65 of 75 lines clear the same test.  **Gate on
require_signals.comb_grid_db before trusting anything here**: this estimator cannot tell an
absent comb from a hard one, and it will return a confident number either way.
"""
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import require_signals as _RS

COMB = 32000.0
MIN_LINES = 20
RESID_MAX_HZ = 50.0        # fit residual; a good fit on real data sits far below this


def correct(f_apparent_hz, lo_req_hz, scale, direct=True, intercept_lo_err_hz=None):
    """Apparent absolute frequency -> true, with the DDC truncation term included.

    `intercept_lo_err_hz`, when the comb fit provides it, MEASURES the LO error and is used in
    preference to the truncation model.  Otherwise the model supplies it, and in tuner mode
    (`direct=False`) neither applies -- the R820T does the conversion and the 22-bit DDC
    truncation has not been shown to bite there."""
    from dongle_tune import ddc_residual
    b = f_apparent_hz - lo_req_hz
    if intercept_lo_err_hz is not None:
        return (lo_req_hz - intercept_lo_err_hz + b) * scale
    return (lo_req_hz - ddc_residual(lo_req_hz, applies=direct) + b) * scale


def comb_scale(x, rate, comb=COMB, notch_bb=(), prom_db=10.0):
    """Return (scale, spacing_hz, n_lines, resid_hz). scale is (1+eps).

    ⚠ Do NOT write `f_true = f_apparent * scale` -- that omits the DDC truncation term and is
    wrong by up to 2441 ppb at a 2.5 MHz tune. Use `correct()`."""
    per = int(round(rate / comb))
    if abs(rate / comb - per) > 1e-9:
        raise ValueError(f"rate/comb = {rate/comb} must be an integer for an exact fold")
    spb = 1 << int(np.floor(np.log2(x.size / per)))
    n = per * spb
    if n > x.size:
        return float("nan"), float("nan"), 0, float("nan")
    binhz = rate / n
    X = np.fft.fft(x[:n] * np.hanning(n))
    Pw = X.real.astype(np.float64) ** 2 + X.imag.astype(np.float64) ** 2

    # The ATSC pilot is 5441 Hz off-grid -- never ON a line, but well inside a line-search
    # window and ~25 dB above the comb. Notch it and any other dominant carrier first.
    for bb in notch_bb:
        k = int(round(bb / binhz)) % n
        w = max(int(25e3 / binhz), 4)
        Pw[(np.arange(k - w, k + w + 1)) % n] = np.median(Pw)
    Pw = _RS._notch_carriers(Pw, rate, n, k=4)

    # Fold for the grid phase -- 75 lines coherently, which is where the SNR is -- then
    # measure each line WHERE IT IS PREDICTED rather than where the biggest peak happens to be.
    fold = Pw.reshape(per, spb).mean(axis=0)
    k0 = int(np.argmax(fold))
    w = max(int(0.004 * spb), 8)
    pos = []
    for j in range(per):
        c = j * spb + k0
        if c - w < 1 or c + w + 1 >= n:
            continue
        seg = Pw[c - w: c + w + 1]
        m = int(np.argmax(seg))
        if m == 0 or m == 2 * w:
            continue
        if seg[m] < np.median(seg) * 10.0 ** (prom_db / 10.0):
            continue                      # prominence against the window's OWN floor
        y0, y1, y2 = (np.log(seg[m - 1] + 1e-300), np.log(seg[m] + 1e-300),
                      np.log(seg[m + 1] + 1e-300))
        den = y0 - 2 * y1 + y2
        d = 0.5 * (y0 - y2) / den if den != 0 else 0.0
        if not np.isfinite(d) or abs(d) > 1.0:
            d = 0.0
        pos.append(c - w + m + d)
    if len(pos) < MIN_LINES:
        return float("nan"), float("nan"), len(pos), float("nan")

    # REGRESS AGAINST HARMONIC INDEX, NOT BLOCK INDEX. Bin position wraps at n (negative
    # baseband lives at the top of the array) and the comb does not fill the band edge to
    # edge, so block index is not line index and fitting against it bakes a step into the
    # slope -- measured -5.9 ppm for a true +12.0. Recover the index from each line's own
    # frequency instead, via the median gap, which survives both the wrap and any gaps.
    pos = np.asarray(pos, float)
    bb = np.where(pos > n / 2.0, pos - n, pos) * binhz
    bb = np.sort(bb)
    g = float(np.median(np.diff(bb)))
    if not (0.5 * comb < g < 1.5 * comb):
        return float("nan"), g, len(bb), float("nan")
    idx = np.concatenate([[0.0], np.cumsum(np.round(np.diff(bb) / g))])
    for _ in range(4):
        A = np.vstack([idx, np.ones(idx.size)]).T
        sl, ic = np.linalg.lstsq(A, bb, rcond=None)[0]
        r = bb - (sl * idx + ic)
        sd = float(np.std(r))
        keep = np.abs(r) < 2.5 * sd if sd > 0 else np.ones(idx.size, bool)
        if keep.all() or keep.sum() < MIN_LINES:
            break
        idx, bb = idx[keep], bb[keep]
    resid = float(np.std(bb - (sl * idx + ic)))
    if not (sl > 0 and idx.size >= MIN_LINES and resid < RESID_MAX_HZ):
        return float("nan"), float(sl), int(idx.size), resid
    return comb / float(sl), float(sl), int(idx.size), resid


def _selftest():
    rate, lo, nsamp = 2.4e6, 519.209e6, 2457600
    pilot = 518.309440559e6
    rng = np.random.default_rng(3)
    for eps in (+12e-6, -30e-6, 0.0):
        t = np.arange(nsamp) / rate
        x = (0.05 * (rng.standard_normal(nsamp) + 1j * rng.standard_normal(nsamp))).astype(np.complex64)
        for k in range(int(np.ceil((lo - 1.15e6) / COMB)), int((lo + 1.15e6) / COMB) + 1):
            x += (0.02 * np.exp(2j * np.pi * ((k * COMB) / (1 + eps) - lo) * t)).astype(np.complex64)
        x += (0.5 * np.exp(2j * np.pi * (pilot / (1 + eps) - lo) * t)).astype(np.complex64)
        sc, sp, nl, rs = comb_scale(x, rate, notch_bb=(pilot / (1 + eps) - lo,))
        err = (sc - 1.0 - eps) * 1e6
        print(f"  eps {eps*1e6:+7.2f} ppm -> fit {(sc-1)*1e6:+7.2f} ppm  ({nl} lines, "
              f"resid {rs:.3f} Hz)  error {err:+.4f} ppm")
        assert abs(err) < 0.5, f"scale wrong by {err:+.3f} ppm"
    print("selftest OK -- and note this passing says NOTHING about a real capture; gate on"
          "\n  require_signals.comb_grid_db, because an absent comb also yields a number.")


if __name__ == "__main__":
    _selftest()
