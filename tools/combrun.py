#!/usr/bin/env python3
"""Long comb-referenced run on an on-air carrier: the dongle's TCXO removed, block by block.

WHAT THIS MEASURES AND WHY IT IS NEW. An RTL-SDR's LO and sample clock come from one
crystal, so every apparent frequency is scaled by that crystal's error -- tens of ppm,
wandering with temperature. That wander has dominated every long run we have done on a
cheap node: ADEV rising as tau^0.6 past a minimum at 20 s is the TCXO, not the transmitter.

The comb fixes it. Its lines sit at exact multiples of 32 kHz in PHC time, which is
GNSS-disciplined, so fitting the comb grid in the SAME capture measures the dongle's clock
error at that instant and the carrier can be corrected by it. Comb and carrier share the
LO, the sample clock and the whole analogue path, so the error is common-mode and divides
out. What is left is the transmitter.

THE ARITHMETIC, STATED ONCE SO THE SIGN IS NOT GUESSED. With clock ratio r = actual/nominal,
a true RF frequency F appears at F/r. So:
    r          = 32000 / (fitted comb spacing in apparent Hz)
    F_true     = F_apparent * r
A dongle reading 32003 Hz for the comb spacing is running slow by 94 ppm, and every carrier
it reports is low by the same factor.

WHAT IS STORED. Derived quantities only -- 6 hours of raw IQ at 2.4 MS/s is ~200 GB. Each
block writes one JSON line carrying the comb fit, the carrier estimate before and after
correction, the pedestal control, and every health check, so a bad block can be excluded
afterwards on evidence rather than on suspicion.
"""
import argparse, json, math, os, sys, time
import numpy as np
sys.path.insert(0, "/home/bob"); sys.path.insert(0, "/home/bob/tools")
from radiolock import radio
# CAPTURE IMPORTS ARE LAZY-TOLERANT, 2026-09-24. `from rtldirect import Rtl` at module level
# made this file unimportable wherever librtlsdr is absent -- which now includes the bench
# itself, since no RTL-SDR is on any bus. That took the ANALYSIS half down with the capture
# half: `zp_spectrum` and `peak_at` are pure numpy and are the estimators our own record says
# to use in preference to a hand-rolled interpolator, so a dongle library must not gate them.
# Failing here also fails LOUDLY AND LATE -- at the first call rather than at import -- which
# is the right time, because a caller that only analyses never reaches it.
try:
    from rtldirect import Rtl
except OSError as _e:                                    # librtlsdr not present
    _RTL_IMPORT_ERROR = _e

    def Rtl(*a, **k):                                    # noqa: N802 -- matches the class name
        raise OSError(f"rtldirect unavailable in this process: {_RTL_IMPORT_ERROR}")
import combcompress as cc

COMB_HZ = 32000.0
_pn511 = None


def load_pn511():
    global _pn511
    try:
        from pn511_block import pn511_block
        _pn511 = pn511_block
        return True
    except Exception as e:
        print(f"  PN511 unavailable ({e}) -- continuing without it")
        return False


ZP = 8          # zero-padding factor for the fine estimator


def zp_spectrum(x):
    """ONE zero-padded spectrum per block, reused for every line and the carrier.

    FLOAT64 THROUGHOUT. numpy 2's fft PRESERVES complex64 rather than promoting, and under
    NEP 50 a Python float plus a float32 scalar yields float32 -- whose spacing at 519 MHz
    is exactly 32 Hz. Frequencies then quantise to 32 Hz steps and read as a perfectly
    stable measurement: 12 blocks gave a carrier standard deviation of 0.0 mHz, which is
    not precision but collapse. The tell was a number too GOOD, not a number wrong."""
    n = len(x)
    w = np.asarray(x, dtype=np.complex128) * np.hanning(n)
    X = np.fft.fftshift(np.fft.fft(w, n*ZP))
    P = np.abs(X)
    return P, np.log(P + 1e-30), n


def peak_at(P, L, n, fc, rate, want_hz, search_hz):
    """Hanning + zero-padded interpolation on the LOG magnitude (Survey's estimator).

    VALIDATED BEFORE USE. Stepping a synthetic tone across one bin and measuring bias
    against fractional bin position: Jacobsen raw spans 3864 mHz, Jacobsen x1.36 spans
    9730 mHz (worse than doing nothing), this spans 2.25 mHz. Against the deployed
    function on known tones the residual error is 0.06 mHz. For scale, 1e-11 at 518 MHz
    is 5.2 mHz.

    THE SAME ESTIMATOR IS USED FOR COMB LINES AND CARRIER, deliberately: the measurement
    is a RATIO, so any residual bias is common-mode and divides out."""
    M = n*ZP
    binhz_zp = float(rate)/float(M)
    ctr = M//2
    lo = int(ctr + (want_hz - search_hz - fc)/binhz_zp)
    hi = int(ctr + (want_hz + search_hz - fc)/binhz_zp)
    lo, hi = max(1, lo), min(M-1, hi)
    if hi - lo < 3:
        return None
    k = lo + int(np.argmax(P[lo:hi]))
    if k < 1 or k >= M-1:
        return None
    a, b, c = float(L[k-1]), float(L[k]), float(L[k+1])
    d = 0.5*(a - c)/(a - 2*b + c) if (a - 2*b + c) != 0 else 0.0
    off = (float(k) + float(d) - float(ctr)) * binhz_zp
    w = slice(max(0, k-4000), min(M, k+4000))
    local = 20*float(np.log10(P[k] + 1e-30)) - 20*float(np.log10(np.median(P[w]) + 1e-30))
    return {"hz": float(fc) + off, "snr_db": local}


def _sample_lines(ns, fs, ws, ks, keep, slope, intercept):
    """Retain a plottable SAMPLE of the (harmonic number, measured frequency) pairs.

    Everything clock_ratio returns besides this is a REDUCTION: slope, intercept, residual
    and line count cannot reconstruct the scatter they came from.  On 2026-09-26 a request
    for the obvious diagnostic plot -- measured line frequency against harmonic number, the
    picture that *defines* what slope and intercept mean -- could not be answered from any
    artifact we hold, for every run ever taken with this function.  That is the standing
    retain-a-sample-of-the-raw rule biting the tool whose own docstring argues for the fit.

    THE DECIMATION KEEPS EVERY REJECTED LINE AND SAMPLES ONLY THE KEPT ONES.  An even
    decimation over all lines would drop the trimmed outliers, and those are the entire
    reason the trimming loop exists: a captured line that moved the fit is precisely what a
    reader needs to see.  Same failure as any aggregation chosen for readability -- it
    removes the thing the record existed to show.  Rejected lines are few by construction
    (0-3 of 41 in healthy data), so keeping all of them is cheap and keeping none is fatal.

    Returns None rather than raising: a diagnostic must never be able to fail a measurement.
    """
    try:
        rej = np.flatnonzero(~keep)
        kep = np.flatnonzero(keep)
        budget = max(0, LINES_SAMPLE_MAX - len(rej))
        take = (kep if len(kep) <= budget
                else kep[np.linspace(0, len(kep)-1, budget).round().astype(int)])
        idx = np.sort(np.concatenate([rej, take]).astype(int))
        return [{"n": int(ns[i]), "hz": float(fs[i]),
                 "snr_db": float(10*np.log10(ws[i])),
                 "resid_hz": float(fs[i] - (slope*ns[i] + intercept)),
                 "k": int(ks[i]), "kept": bool(keep[i])} for i in idx]
    except Exception:
        return None


def _validate_anchor(cand_hz, n_anchor, f_pred, tol_hz):
    """Accept a candidate anchor ONLY if it sits on the fitted grid.  Returns a dict or None.

    The defect this replaces: harmonic number was assigned by `round(found_hz*r/COMB)`, and
    round() always yields an integer -- so an OFF-GRID feature was silently promoted to a
    labelled harmonic and n*COMB was then used as absolute truth downstream.

    Pure arithmetic on purpose, so it can be tested without a spectrum.  Returning None rather
    than a best guess is the point: a default here looks authoritative and is computed from
    nothing.
    """
    if cand_hz is None or not n_anchor or n_anchor <= 0 or not tol_hz or tol_hz <= 0:
        return None
    off = float(cand_hz) - float(f_pred)
    if abs(off) > tol_hz:
        return None
    return {"n": int(n_anchor), "pred_hz": float(f_pred),
            "offgrid_hz": off, "tol_hz": float(tol_hz)}


# How many (n, f) pairs to retain per fit.  Small on purpose: the point is a plottable
# SAMPLE, not the raw record.  Every REJECTED line is kept regardless of this cap.
LINES_SAMPLE_MAX = 64


def clock_ratio(P, L, n, fc, rate, S_bins, b0_bins, binhz, nlines=41, comb_hz=None):
    # ddof=2 ON EVERY RESIDUAL STD BELOW -- these are residuals from a TWO-parameter
    # (slope, intercept) fit, so the unbiased divisor is n-2, not n.  numpy defaults to
    # ddof=0, which biases every residual low by sqrt((n-2)/n): 5.1% at n=20, 2.5% at
    # n=41, 1.5% at n=67.  Three consequences, all measured 2026-09-21:
    #   * the PARITY SELECTION below compares subsets of DIFFERENT SIZE, so the small
    #     one gets a 2.7% systematic head start.  Simulated 20,000 trials with one comb
    #     and all subsets drawn identical: the correct 41-point set won 0.0% of the time
    #     at ddof=0 and 6.0% at ddof=2.  (The residual 94% is a separate variance effect
    #     -- see the parity note below -- which is why the real fix is to gate the split.)
    #   * the TRIMMING threshold 4.0*sd is correspondingly tight, so the fit trims harder
    #     the fewer lines it has.
    #   * `fit_resid_hz` is a QUALITY figure that is not comparable between captures with
    #     different line counts -- which matters directly when raising `nlines`.
    # Credit: Survey isolated ddof as the second, independent bias after our two
    # simulations of the same selection disagreed (0.0% vs 4.1%).
    r"""Separate the SAMPLE-CLOCK ratio from the LO offset by a two-parameter fit.

    The model, writing LO_act for the LO the tuner actually produced and LO_rep for what it
    reported, and r for the sample-clock ratio:

        f_apparent(n) = [LO_rep - LO_act/r]  +  (32000/r) * n
                        \_____ intercept ____/    \__ slope __/

    So a straight line through (harmonic number, measured frequency) gives BOTH: the SLOPE
    carries r and is immune to the LO offset, while the INTERCEPT measures the offset.

    Averaging r_i = n_i*32000/f_i instead -- which is what this did before -- uses the
    absolute positions and so folds the LO offset straight into r. That is why r came out
    frequency-dependent: +28.233 ppm at 519 MHz against +27.127 ppm at 543 MHz on ONE
    crystal, stable to 0.011 ppm over 6.2 hours. One oscillator, two answers.

    Taking it from the coarse grid SPACING instead is immune to the offset but hopeless for
    precision -- the coarse fit works at bin resolution and returned +11.6 and -109.7 ppm on
    the two channels. The fine line positions fitted over the full span are the way to get
    both properties at once."""
    # The comb frequency is a CONDITION of the measurement, not a constant of the
    # universe.  It defaults to COMB_HZ so existing callers are unchanged, but any
    # code path that depends on it being 32 kHz should pass it explicitly -- a
    # wrong comb frequency does not fail, it hides inside the fitted scale
    # (`comb-frequency-choice`: 64 kHz reads as a silent +64 ppm).
    COMB = float(comb_hz) if comb_hz else COMB_HZ
    found = []
    rs, ws, ns, fs, ks_used = [], [], [], [], []
    half = nlines//2
    for k in range(-half, half+1):
        f_coarse = fc + (b0_bins + k*S_bins)*binhz
        if not (fc - 0.45*rate < f_coarse < fc + 0.45*rate):
            continue
        pk = peak_at(P, L, n, fc, rate, f_coarse, 0.10*COMB)
        if pk is None or pk["snr_db"] < 6:
            continue
        if abs(pk["hz"] - f_coarse) > 0.25*COMB:
            continue
        # HARMONIC NUMBERS COME FROM THE GRID INDEX, NOT FROM 41 SEPARATE ROUNDINGS.
        # Rounding each line independently is one coin-flip per line, and the coin is
        # nearly fair: the LO sits about -14.8 kHz off, so every line lands at n - 0.46,
        # only 0.04 from flipping to n-1. A line pulled ~1.2 kHz by an ambient signal
        # flips, and ONE flipped line among 41 injects a ~800 Hz residual into a fit whose
        # clean value is 0.07 Hz -- measured: ch22 0.07 Hz, ch26 860.84 Hz, same code,
        # same block count, 24 MHz apart.
        #
        # Consecutive detected lines differ by exactly one harmonic, so indexing off the
        # grid makes ONE rounding decision instead of 41. An error then shifts every line
        # together, which shows up as a constant offset and is obvious, rather than as
        # scatter that quietly wrecks the slope.
        found.append((k, pk))
    if len(found) < 8:
        return None
    # one rounding, on the line closest to band centre
    #
    # ⚠ THIS ROUNDING IS UNIQUE ONLY WHILE |apparent LO offset| < COMB/2, AND ONE OF OUR
    # RECEIVERS IS 7 Hz FROM THAT BOUNDARY.  It is NOT the anchor defect (_validate_anchor):
    # the lines found here are already on-grid, and every nh indexes off this one rounding, so a
    # mis-round relabels the WHOLE comb by the same integer.  That is loud rather than silent --
    # the slope is fitted from differences in n and so is immune, while the intercept shifts by
    # exactly one spacing, -32,000 Hz, which no control would miss.
    #
    # What makes it worth a guard rather than a footnote: the comb grid BBG0 RECEIVES at 519 MHz
    # is displaced -13,950 +- 6 Hz from nominal on all 71 lines (Survey, 32 blocks, 0.07 Hz rms),
    # leaving 2,050 Hz of the 16,000 Hz margin -- 87% of the way to mislabelling -- while Survey
    # also measured Delta_f_LO drifting +18 Hz per 60 s as BBG0 warms.  So a receiver can CROSS
    # the boundary partway through a run, flipping the comb index by one and stepping the
    # intercept by 32 kHz mid-dataset, with the slope looking perfect either side.
    #
    # ⚠ CORRECTED 2026-09-26: an earlier version of this comment cited "the RSPduo's measured LO
    # offset of -15,993 Hz, a margin of SEVEN HERTZ".  DO NOT REINSTATE THAT NUMBER.  It is
    # retracted twice over by our own earlier work:
    #   * 2026-09-22-wwv-tune-test-blocked-by-antenna.md diagnosed -15,993.4 Hz as EXACTLY HALF A
    #     SPACING (-0.4998), i.e. the comb-grid-half-spacing-degeneracy -- fit_grid locked onto
    #     the MIDPOINTS on an arm whose discriminant was 1.89 dB, essentially no comb.  Expected
    #     there was +4,000 Hz.  A degenerate fit onto empty spectrum returns a beautifully small
    #     residual, which is why it looked like the GOOD arm.
    #   * 2026-09-18-comb-offset-is-not-an-LO.md had already shown the intercept is not an LO
    #     offset at all, by measuring it on a BasicRX -- no mixer, no synthesiser, so an LO term
    #     CANNOT EXIST -- where the fit correctly returned -0.09 to -0.32 Hz at 0.0006 Hz
    #     residual, then +4,388 Hz above ~62 MHz, agreeing with the RSPduo's +4,406 Hz at 80 MHz.
    #     Two architectures, one with a mixer and one without, 21 Hz apart on a 4.4 kHz offset:
    #     the quantity belongs to the COMB or the INJECTOR PATH, not to any receiver's LO.
    # Half a spacing IS 16,000 Hz, so any hypothesis whose signature is "displacement near
    # 16,000" collides with this degeneracy and must rule it out FIRST -- check the discriminant
    # before believing an intercept.
    #
    # DETECTION, not avoidance: because the step is exactly +-COMB and the slope is unaffected,
    # a jump of ~one spacing in `intercept_hz` between consecutive blocks IS the signature.
    # Unwrap on that, do not try to pick the right integer from a single block -- a single block
    # near the boundary genuinely does not determine it.  Print the second-nearest candidate
    # when the margin is small.
    k_ref, pk_ref = min(found, key=lambda t: abs(t[0]))
    n_ref = round(pk_ref["hz"]/COMB)
    if n_ref <= 0:
        return None
    for k, pk in found:
        nh = n_ref + (k - k_ref)
        ns.append(float(nh)); fs.append(pk["hz"]); ks_used.append(k)
        ws.append(10**(pk["snr_db"]/10.0))
        rs.append(nh*COMB/pk["hz"])
    if len(ns) < 8:
        return None
    ns = np.array(ns); fs = np.array(fs); ws = np.array(ws); rs = np.array(rs)
    ks = np.array(ks_used, float)

    # TWO INTERLEAVED COMBS ARE POSSIBLE, so fit each PARITY and keep the better.
    #
    # Measured at 543 MHz: the window holds two line sets, each spaced exactly 64000 Hz,
    # offset from each other by 29817.6 Hz -- not the 32000 that one comb would give. The
    # stronger set (35-37 dB) sits at mod 32000 ~ 17290, consistent with our comb plus the
    # -14.8 kHz LO offset; the weaker (30-32 dB) is something else. A fitter assuming one
    # 32 kHz grid alternates between them and produces residuals that flip sign every line:
    # +1125, -1054, +1129, -1050, ... Trimming cannot help, because it is not an outlier --
    # half the points are systematically wrong.
    #
    # Fitting by parity costs nothing when there is only one comb (both halves give the
    # same answer) and rescues the case when there are two.
    def fit_subset(sel):
        if sel.sum() < 8:
            return None
        W = ws[sel]/ws[sel].sum()
        n_, f_ = ns[sel], fs[sel]
        mn, mf = float((W*n_).sum()), float((W*f_).sum())
        var = float((W*(n_-mn)**2).sum())
        if var <= 0:
            return None
        sl = float((W*(n_-mn)*(f_-mf)).sum())/var
        ic = mf - sl*mn
        return sl, ic, float(np.std(f_ - (sl*n_ + ic), ddof=2)), int(sel.sum())

    cands = []
    for lab, sel in (("all", np.ones(len(ns), bool)),
                     ("even", (ks % 2) == 0), ("odd", (ks % 2) != 0)):
        got = fit_subset(sel)
        if got:
            cands.append((got[2], lab, sel, got))
    if not cands:
        return None
    cands.sort(key=lambda t: t[0])
    _, parity, best_sel, _ = cands[0]

    # ROBUST straight-line fit on the chosen subset: fit, reject outliers, refit.
    #
    # A comb line's search window can be captured by something that is not a comb line.
    # ch26's 2.4 MHz window sits INSIDE the ATSC channel (541.8-544.2 MHz), so live
    # payload -- which moves with programme content -- sometimes wins the argmax within
    # 0.25 of a spacing. A single captured line among 41 wrecks a plain least-squares fit
    # while leaving every other diagnostic looking healthy: measured on two runs an hour
    # apart, same code and same pad, 73 lines found and 41 used in both, discriminant 16.2
    # against 16.5 dB, and fit residuals of 0.03 Hz and 1087.76 Hz.
    #
    # Trimming is the whole fix. The comb lines are exactly collinear by construction, so
    # anything far off the line is not one of them.
    keep = best_sel.copy()
    slope = intercept = None
    for _ in range(4):
        W = ws[keep]/ws[keep].sum()
        n_, f_ = ns[keep], fs[keep]
        mn, mf = float((W*n_).sum()), float((W*f_).sum())
        var = float((W*(n_-mn)**2).sum())
        if var <= 0 or keep.sum() < 8:
            return None
        slope = float((W*(n_-mn)*(f_-mf)).sum())/var
        intercept = mf - slope*mn
        res = fs - (slope*ns + intercept)
        sd = float(np.std(res[keep], ddof=2))
        if sd <= 0:
            break
        new = best_sel & (np.abs(res) < max(4.0*sd, 5.0))   # 5 Hz floor
        if new.sum() < 8 or (new == keep).all():
            break
        keep = new
    if slope is None or keep.sum() < 8:
        return None
    r_slope = COMB/slope
    resid = fs[keep] - (slope*ns[keep] + intercept)
    n_trimmed = int((~keep).sum())
    # THE LO OFFSET, from the intercept. Model: f_app = [LO_rep - LO_act/r] + (32000/r)*n,
    # so intercept = LO_rep - LO_act/r with LO_rep = fc, giving LO_act = (fc - intercept)*r
    # and the offset delta = LO_rep - LO_act. Logged per block because
    # rtlsdr_get_center_freq reports the REQUEST, not the reality -- so storing the measured
    # offset makes every absolute frequency in the file retrospectively correctable.
    lo_err = float(fc - (fc - intercept)*r_slope) if r_slope else None

    # THE OTHER PARITY IS THE INTERFERER. Two interleaved 64 kHz combs are present; we fit
    # the stronger and discard the weaker, so its parameters are already in hand. Recording
    # them costs nothing and answers "was an unidentified comb in the band during this
    # measurement" from data rather than from memory.
    other = None
    other_sel = ((ks % 2) != 0) if parity == "even" else ((ks % 2) == 0)
    if parity != "all" and other_sel.sum() >= 8:
        g2 = fit_subset(other_sel)
        if g2:
            sl2, ic2, res2, n2 = g2
            # offset between the two grids at band centre, and how strong it is
            f_mid_ours = slope*float(np.median(ns[keep])) + intercept
            f_mid_other = sl2*float(np.median(ns[keep])) + ic2
            other = {"spacing_hz": float(sl2), "n_lines": int(n2),
                     "resid_hz": float(res2),
                     "offset_hz": float(f_mid_other - f_mid_ours),
                     "level_db": float(10*np.log10(np.mean(ws[other_sel]))),
                     "level_rel_db": float(10*np.log10(np.mean(ws[other_sel])
                                                       / np.mean(ws[keep])))}
    return {"r": float(r_slope), "n_used": int(keep.sum()), "n_trimmed": n_trimmed,
            "parity": parity,
            # the fit's INPUTS, decimated -- see _sample_lines.  slope/intercept are the
            # line through these; plot hz against n to see what the fit actually saw.
            "lines": _sample_lines(ns, fs, ws, ks, keep, slope, intercept),
            "lines_total": int(len(ns)),
            "slope_hz_per_n": float(slope), "intercept_hz": float(intercept),
            "scatter_ppm": float(np.std(rs)*1e6),
            "sem_ppm": float(np.std(rs)/math.sqrt(len(rs))*1e6),
            "r_abs": float(np.sum(rs*ws)/np.sum(ws)),
            "fit_resid_hz": float(np.std(resid, ddof=2)),
            "lo_err_hz": lo_err, "interferer": other,
            # THE MODEL'S FIXED-OFFSET TERM, exposed because the CARRIER correction needs
            # it and lo_err_hz is a derived quantity, not this.  The model in this
            # function's docstring is  reported = intercept + true/r,  so the inversion
            # is  true = (reported - intercept) * r.  Correcting by the slope ALONE
            # leaves the intercept in the answer.
            #
            # MEASURED 2026-09-23 on BBG0, 601 blocks, two tunes interleaved: slope-only
            # gave +274 and +172 ppb (102 ppb of pure TUNE DEPENDENCE); slope+intercept
            # gave +13.4 and +14.3 ppb, spread 0.92 ppb.  So ~260 ppb of what we had been
            # calling a clock error was the intercept, and the tune dependence was 99%
            # of it.
            #
            # The intercept is also DERIVABLE for this chip: librtlsdr programs the DDC
            # NCO into a 22-bit register (regs 0x19/0x1a/0x1b) as
            # if_freq = (f * 2^22) / xtal with INTEGER division, so the truncation
            # residual is (floor(x)-x) * xtal/2^22 with a step of 6.866455 Hz at
            # xtal = 28.8 MHz.  Computed: 2.655 Hz at 9.984 MHz, 1.526 at 10.300.
            # Fitted intercept: 2.604 and 1.573.  Agreement 0.05 Hz at both tunes,
            # from chip arithmetic and an RF fit independently.
            "intercept_hz": float(intercept) if intercept is not None else None}


def block(a, nfft, tune, carrier_hz, index=0):
    r = Rtl(index, rate=a.rate, freq=tune, direct=0, gain=a.gain)
    try:
        t0 = time.time()
        x, rep = r.capture(a.nsamp)
        fc_a, rate_a, gain_a = float(r.freq), float(r.rate), r.gain
    finally:
        r.close()
    out = {"t": t0, "fc": fc_a, "rate_nom": rate_a, "gain": gain_a,
           "clean": bool(rep.get("clean")), "why": rep.get("why"),
           "short_buffers": rep.get("short_buffers")}
    if x is None or not rep.get("clean"):
        return out
    out["adc_peak"] = float(max(np.abs(x.real).max(), np.abs(x.imag).max()))
    out["clip_frac"] = float(np.mean((np.abs(x.real) >= 1.0) | (np.abs(x.imag) >= 1.0)))
    Xc = np.fft.fftshift(np.fft.fft(np.asarray(x[:nfft], dtype=np.complex128)
                                    * np.hanning(nfft)))
    P = 20*np.log10(np.abs(Xc) + 1e-20)
    Pz, Lz, nz = zp_spectrum(x[:nfft])
    binhz = rate_a / nfft
    f = fc_a + (np.arange(nfft) - nfft//2) * binhz
    out["floor_db"] = float(np.median(P))

    g = cc.fit_grid(P, fc_a, rate_a, nfft)
    if g is None:
        out["comb"] = None
    else:
        S, b0, nline, rms = g
        sp = S * binhz
        on, mid, non, nmid, _ = cc.on_and_mid(P, nfft, S, b0)
        # CLOCK RATIO FROM A LINE'S ABSOLUTE POSITION, NOT FROM THE SPACING.
        # The spacing gives a 32 kHz lever: 1 ppm moves it 0.032 Hz, so r is resolved to
        # ~0.15 ppm at best, while correcting a 518 MHz pilot to 0.1 Hz needs 0.0002 ppm.
        # A line's absolute position carries the full 518 MHz of leverage instead. Its
        # true frequency is exactly n*32 kHz in PHC time, and n is unambiguous because a
        # few ppm moves the line ~1.5 kHz against a 16 kHz half-spacing.
        # The coarse fit locates a line; the FINE estimator measures it. fit_grid works
        # at bin resolution (2.29 Hz), and r must be known to ~5e-12 to correct a 518 MHz
        # carrier to 0.1 Hz -- that needs the line to ~0.003 Hz, not 2.29.
        # ANCHOR LINE: the comb line nearest the carrier, measured with the SAME estimator
        # in the SAME spectrum. This is what makes the difference formulation possible --
        # writing d for the LO error,
        #     f_apparent = LO_actual + d + (F - LO_actual)/r
        # so d CANCELS in (f_pilot_apparent - f_anchor_apparent), and
        #     F_pilot = F_anchor + (f_pilot_app - f_anchor_app) * r
        # needs only a coarse r, because it multiplies a ~690 kHz difference rather than a
        # 518 MHz absolute: r good to 1 ppm leaves 0.69 Hz.
        cr = clock_ratio(Pz, Lz, nz, fc_a, rate_a, S, b0, binhz)
        # ANCHOR ON A FIT-VALIDATED ON-GRID LINE, INDEXED BY n FROM THE FIT.
        #
        # This was a windowed argmax around a COARSE-grid prediction, with the harmonic number
        # then assigned by `round(anchor_hz*r/COMB)`.  round() always returns an integer, so an
        # OFF-GRID feature was silently promoted to a labelled harmonic and everything downstream
        # treated n*32000 as absolute truth.
        #
        # ⚠ THE MOTIVATING CASE WAS RETRACTED THE SAME DAY, and the corrected version is a
        # BETTER argument for this design rather than a weaker one.  Recorded in full because the
        # retracted reading is the one a reader will reconstruct from the old code.
        #
        # First reading (WRONG): at ch22 / 519.0 MHz the old anchor locked to 518.322094 MHz and
        # labelled it 16198; that point is +18,094 Hz above odd 16197 and -13,906 Hz below even
        # 16198, so it was called off-grid in both parities and not a comb line.
        #
        # Corrected (Survey, 32 clean blocks, robust estimator, +-1.5 kHz windows, 71 lines per
        # block on-grid to 0.07 Hz rms): THE RECEIVED COMB GRID IS DISPLACED from the nominal
        # harmonic grid by -13,950 +- 6 Hz on EVERY line, both parities, while the ch22 pilot
        # shows only ~-37 Hz.  Comb and pilot see different offsets.  So the received line 16198
        # sits at 16198*32000 - 13,950 = 518,322,050, the anchor found 518,322,094 -- 44 Hz away,
        # a REAL LINE CORRECTLY LABELLED.  "Off-grid in both parities" was true against NOMINAL
        # and false against the FIT.  lo_err_hz = -13,906 was the displacement; the arithmetic
        # was right.
        #
        # SO WHY KEEP THIS FIX?  Because `round(found/COMB)` indexes against the NOMINAL grid, and
        # is therefore correct only while |displacement| < COMB/2 = 16,000 Hz.  On this case it
        # was right with 2,050 Hz to spare -- 87% of the way to mislabelling -- and the RSPduo on
        # the same bench sits 7 Hz from that boundary with Delta_f_LO drifting +18 Hz/60 s as it
        # warms.  Deriving n from the FIT removes the ambiguity entirely, because the fit knows
        # where the lines actually are.  The old rule was not wrong here; it was LUCKY, by a
        # margin smaller than one receiver's measured drift.
        #
        # Parity was never the issue either way: |tan(pi*n*e)| puts the even family at -8.9 dB for
        # delta = 212 ps and -0.4 dB for a 15 ppm duty error at this n, so even windows are
        # POPULATED at these harmonic numbers.  Odd-only would halve the usable lines and prevent
        # nothing.  ⚠ And under a reflected-grid (image) mechanism parity LABELS can invert, so
        # any parity-derived quantity at these n is held pending the mechanism.
        anchor = None
        if cr and cr.get("slope_hz_per_n") and cr.get("intercept_hz") is not None:
            sl, ic = cr["slope_hz_per_n"], cr["intercept_hz"]
            n_anchor = int(round((carrier_hz - ic) / sl)) if sl else None
            if n_anchor and n_anchor > 0:
                f_pred = sl*n_anchor + ic
                # NARROW window: a fitted line is known to the fit residual, not to +-10% of a
                # comb spacing.  Widening this is what let a sideband win.
                tol = max(4.0*(cr.get("fit_resid_hz") or 0.0), 0.02*COMB_HZ)
                cand = peak_at(Pz, Lz, nz, fc_a, rate_a, f_pred, tol)
                v = _validate_anchor((cand or {}).get("hz"), n_anchor, f_pred, tol)
                if v:
                    anchor = dict(cand); anchor.update(v)
                else:
                    # REFUSE, rather than label whatever was found. A default here is worse than
                    # a missing value: it looks authoritative and is computed from nothing.
                    anchor = None
                    anchor_reject = {"n_tried": n_anchor, "pred_hz": f_pred, "tol_hz": float(tol),
                                     "found_hz": (cand or {}).get("hz"),
                                     "why": "no on-grid line within tolerance of the FITTED grid"}
        r_clock = cr["r"] if cr else None
        n0 = cr["n_used"] if cr else 0
        f0 = None
        r_from_spacing = COMB_HZ / sp if sp > 0 else None
        out["comb"] = {"spacing_hz": sp, "resid_hz": rms*binhz, "n_lines": nline,
                       "on_db": on, "mid_db": mid,
                       "discriminant_db": (on - mid) if (on is not None and mid is not None) else None,
                       "r_clock": r_clock, "lines_used": n0,
                       "r_abs": (cr or {}).get("r_abs"),
                       "ppm_abs": ((cr["r_abs"]-1)*1e6 if cr and cr.get("r_abs") else None),
                       "fit_resid_hz": (cr or {}).get("fit_resid_hz"),
                       "n_trimmed": (cr or {}).get("n_trimmed"),
                       "parity": (cr or {}).get("parity"),
                       "lo_err_hz": (cr or {}).get("lo_err_hz"),
                       # retain a plottable sample of the fit inputs (see _sample_lines) plus
                       # the RAW slope/intercept, so a future run's (n,f) scatter is re-drawable
                       "lines": (cr or {}).get("lines"),
                       "lines_total": (cr or {}).get("lines_total"),
                       "slope_hz_per_n": (cr or {}).get("slope_hz_per_n"),
                       "intercept_hz": (cr or {}).get("intercept_hz"),
                       "interferer": (cr or {}).get("interferer"),
                       "anchor_hz": (anchor or {}).get("hz"),
                       "anchor_snr_db": (anchor or {}).get("snr_db"),
                       # n COMES FROM THE FIT and is None when no on-grid line validated.
                       "anchor_n": (anchor or {}).get("n"),
                       "anchor_offgrid_hz": (anchor or {}).get("offgrid_hz"),
                       "anchor_tol_hz": (anchor or {}).get("tol_hz"),
                       "anchor_rejected": (None if anchor else locals().get("anchor_reject")),
                       "r_scatter_ppm": (cr or {}).get("scatter_ppm"),
                       "r_sem_ppm": (cr or {}).get("sem_ppm"),
                       "ppm": (r_clock - 1)*1e6 if r_clock else None,
                       "r_from_spacing": r_from_spacing,
                       "ppm_from_spacing": (r_from_spacing - 1)*1e6 if r_from_spacing else None,
                       "fit_ok": bool(cc.fit_ok({"spacing_hz": sp, "resid_hz": rms*binhz,
                                                 "n_lines": nline}))}
    c = peak_at(Pz, Lz, nz, fc_a, rate_a, carrier_hz, a.search_hz)
    out["carrier"] = c

    # PN511 field-sync availability (Survey's callable). Wrapped defensively despite its
    # contract of returning None rather than raising: a garnish must never be able to end
    # a 6.8 h run. Validated on REAL signal before use, not just synthetically -- ch22
    # gives 16.5 sigma on 36/36 slots while the mirrored band collapses to 6.1 sigma and
    # 0/36, which is what confirms the sideband convention. Survey's own first version had
    # that sign backwards and its synthetic test could not see it, because the test built
    # the signal with the same convention it was checking.
    if a.pn511:
        try:
            out["pn511"] = _pn511(x, rate_a, fc_a, carrier_hz)
        except Exception as e:
            out["pn511"] = None
            out["pn511_error"] = str(e)
    cb = out.get("comb") or {}
    if c and cb.get("r_clock"):
        # ABSOLUTE form -- kept for comparison. Contaminated by the LO error, which is
        # frequency-dependent (1.1049 ppm between 519 and 543 MHz on one crystal).
        out["carrier_corrected_hz"] = c["hz"] * cb["r_clock"]
    if c and cb.get("anchor_hz") and cb.get("anchor_n") and cb.get("r_clock"):
        # DIFFERENCE form -- the LO error cancels. This is the one to believe.
        f_anchor_true = cb["anchor_n"] * COMB_HZ
        out["carrier_diff_hz"] = f_anchor_true + (c["hz"] - cb["anchor_hz"]) * cb["r_clock"]
    return out


def _selftest():
    """Hardware-free check of the line-sample retention.  Returns before any capture.

    The point of this selftest is the FOURTH assertion.  A safeguard that exists and passes
    is not evidence; only one that has FIRED is.  So the case is built to make a naive
    decimation lose the trimmed line -- and the control asserts that a naive one DOES lose
    it, so a future 'simplification' of _sample_lines to an even sample over all lines will
    fail here instead of silently shipping a record with the outliers combed out.
    """
    fails = []
    def chk(name, ok, detail=""):
        print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  -- {detail}" if detail else ""))
        if not ok:
            fails.append(name)

    N = 200
    ns = np.arange(9377, 9377 + 2*N, 2, dtype=float)
    slope, intercept = 31999.9995, -14812.0
    fs = slope*ns + intercept
    ws = np.full(N, 10**3.5)
    ks = np.arange(-N//2, N//2, dtype=float)*2
    keep = np.ones(N, bool)
    fs[137] += 860.0          # a captured line: the 1087 Hz-residual failure mode, real
    keep[137] = False         # which the trimming loop rejects

    out = _sample_lines(ns, fs, ws, ks, keep, slope, intercept)
    chk("returns a sample", bool(out), f"{len(out) if out else 0} of {N} lines")
    chk("respects the cap", out is not None and len(out) <= LINES_SAMPLE_MAX,
        f"{len(out)} <= {LINES_SAMPLE_MAX}" if out else "")

    rej = [d for d in (out or []) if not d["kept"]]
    chk("THE REJECTED LINE SURVIVES DECIMATION",
        len(rej) == 1 and rej[0]["n"] == int(ns[137]),
        f"kept {len(rej)} rejected line(s)" + (f", n={rej[0]['n']}" if rej else ""))
    chk("    and carries its residual, not a cleaned value",
        bool(rej) and abs(rej[0]["resid_hz"] - 860.0) < 1e-6,
        f"resid {rej[0]['resid_hz']:.3f} Hz" if rej else "")
    naive = np.linspace(0, N-1, LINES_SAMPLE_MAX).round().astype(int)
    chk("    (control) a naive even decimation DROPS it, as designed", 137 not in naive)

    kept = [d for d in (out or []) if d["kept"]]
    nn = np.array([d["n"] for d in kept], float)
    ff = np.array([d["hz"] for d in kept])
    A = np.vstack([nn, np.ones_like(nn)]).T
    sl2, ic2 = np.linalg.lstsq(A, ff, rcond=None)[0]
    chk("kept sample recovers the slope", abs(sl2 - slope) < 1e-6, f"{sl2:.7f}")
    chk("kept sample recovers the intercept", abs(ic2 - intercept) < 1e-3, f"{ic2:.3f}")

    # ---- the anchor validator, on the REAL mis-anchor from 2026-09-26 ----
    COMBHZ = 32000.0
    sl, ic = COMBHZ, 0.0                 # an ideal fitted grid, for clarity
    n_odd = 16197
    f_pred = sl*n_odd + ic               # 518.304 MHz, the odd line
    tol = 0.02*COMBHZ                    # 640 Hz
    good = _validate_anchor(f_pred + 120.0, n_odd, f_pred, tol)
    chk("on-grid candidate is ACCEPTED with n from the fit",
        bool(good) and good["n"] == n_odd, f"n={good['n'] if good else None}")

    # THE REAL CASE, on the CORRECTED premise: the received grid is DISPLACED by -13,950 Hz,
    # so 518.322094 MHz IS line 16198 and must be accepted.  An earlier version of this test
    # asserted its REJECTION, having placed the fitted line at nominal -- it encoded a premise
    # that was retracted the same day.
    DISP, n_even = -13950.0, 16198
    f_disp = sl*n_even + DISP
    real = _validate_anchor(518.322094e6, n_even, f_disp, tol)
    chk("A DISPLACED GRID IS HANDLED: the real line is ACCEPTED as 16198",
        bool(real) and real["n"] == n_even,
        f"{518.322094e6 - f_disp:+.0f} Hz from the displaced fitted line, tol {tol:.0f}")

    # and a genuinely off-grid feature against that SAME displaced fit is still refused
    sideband = f_disp + 4460.0            # a sawtooth PM sideband offset off the line.
    # NOT a hardware constant: f_m is a function of the servo's adj (2026-09-26 ruling), so
    # 4,460 Hz is one servo state's value, not 'the' PM spacing. Any number >> tol works here.
    chk("a genuine off-grid feature IS REJECTED against the same fit",
        _validate_anchor(sideband, n_even, f_disp, tol) is None,
        f"+4,460 Hz (one PM spacing) from the line, tol {tol:.0f}")

    # THE LATENT HAZARD, demonstrated rather than asserted: round() indexes against NOMINAL, so
    # it is correct only while |displacement| < COMB/2.  At the MEASURED -13,950 it is right with
    # 2,050 Hz to spare; push the displacement past the limit and it mislabels while the
    # fit-derived n stays correct.
    chk("    round() is RIGHT at the measured displacement -- by 2,050 Hz of luck",
        round((sl*n_even + DISP)/COMBHZ) == n_even,
        f"margin {COMBHZ/2 - abs(DISP):.0f} Hz of {COMBHZ/2:.0f} -- 87% of the way to mislabelling")
    BIG = -16500.0
    f_big = sl*n_even + BIG
    chk("    but round() MISLABELS once the displacement exceeds COMB/2",
        round(f_big/COMBHZ) != n_even, f"round() gives {round(f_big/COMBHZ)}, not {n_even}")
    chk("    while the fit-derived anchor is still CORRECT there",
        (_validate_anchor(f_big, n_even, f_big, tol) or {}).get("n") == n_even)

    chk("a None candidate is rejected, not defaulted",
        _validate_anchor(None, n_odd, f_pred, tol) is None)

    e = np.array([])
    chk("empty input returns empty, not an exception",
        _sample_lines(e, e, e, e, np.array([], bool), 1.0, 0.0) == [])
    chk("all-rejected input keeps them all",
        len(_sample_lines(ns[:5], fs[:5], ws[:5], ks[:5], np.zeros(5, bool),
                          slope, intercept)) == 5)
    chk("a diagnostic failure returns None rather than raising",
        _sample_lines(None, None, None, None, None, None, None) is None)

    print()
    print("FAILURES: " + (", ".join(fails) if fails else "none"))
    return 1 if fails else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channels", default="22:519.0e6:518.309440559e6,26:543.0e6:542.309440559e6",
                    help="chan:tune_hz:pilot_hz, comma separated. Blocks alternate between "
                         "them on ONE dongle. This costs nothing extra because a fresh "
                         "open+tune already happens every block, so the retune risk Survey "
                         "flagged is already being taken either way -- and 12/12 smoke "
                         "blocks were clean.")
    ap.add_argument("--serial", default="BBG0")
    ap.add_argument("--dongles", default="BBG0:22,BBG1:19/22",
                    help="serial:chan[/chan2] per dongle, comma separated. A second "
                         "channel switches at --switch-hours.")
    ap.add_argument("--switch-hours", type=float, default=4.0)
    ap.add_argument("--pn511", action="store_true",
                    help="also score PN511 field syncs per block (Survey's callable)")
    ap.add_argument("--search-hz", type=float, default=20e3)
    ap.add_argument("--rate", type=float, default=2.4e6)
    ap.add_argument("--nsamp", type=int, default=1 << 21)
    ap.add_argument("--gain", type=float, default=22.9)
    ap.add_argument("--period", type=float, default=10.0, help="seconds between blocks")
    ap.add_argument("--hours", type=float, default=8.0)
    ap.add_argument("--no-comb-lock", action="store_true",
                    help="skip the bench-wide comb lock -- ONLY when a peer already "
                         "holds it for you; otherwise the comb is unprotected")
    ap.add_argument("-o", "--out", default="/home/bob/combrun.jsonl")
    # THE LOCK HOLDER IS NOT A CONSTANT. Hardcoding it made `radiolock --status` name
    # "caleb" during anyone else's run, so the one place that answers "who has the bench"
    # lied by construction.
    ap.add_argument("--who", default=os.environ.get("RADIO_WHO", "unknown"),
                    help="lock holder recorded in radiolock --status; SET THIS")
    a = ap.parse_args()
    nfft = 1 << 20
    if a.pn511 and not load_pn511():
        a.pn511 = False
    # ATSC pilot = lower band edge + 309,440.559 Hz exactly = (4.5/286)*(59/3) MHz.
    # NOT 309,441: the rounded value puts a constant -0.441 Hz on every channel,
    # which reads as a 2.3 ppb reference error (see ch9-ch10-gps-referenced -- it
    # cost real time once already). desense7.py had it right; this file did not.
    CH = {"19": (501.0e6, 500.309440559e6), "22": (519.0e6, 518.309440559e6),
          "26": (543.0e6, 542.309440559e6), "27": (549.0e6, 548.309440559e6)}

    # TWO DONGLES, ONE SCHEDULE. Concurrency is TUNER-MODE-ONLY blocked, not universal --
    # MEASURED 2026-09-20 on MadHat with the fixed rtldirect: through the R820T two
    # simultaneous captures both return 0 samples with r82xx i2c write failures; in
    # DIRECT SAMPLING (tuner bypassed) they run clean 15/15 with 0.10 ms median start
    # skew. The old note said they "hang" -- they no longer hang, they fail fast, which
    # is the cancel-off-thread fix. This loop stays sequential because it uses the TUNER;
    # an HF/direct-sampling run may capture both dongles in parallel.
    # B is captured immediately after A inside one loop iteration --
    # an offset of a few seconds, not zero. Far better than the 25 s alternation a single
    # dongle needs, but it is NOT true simultaneity and a differential should not be quoted
    # below ~30 s.
    #
    # B's channel switches once. Survey's call, and it is the right way round: BBG1 is
    # coldest at the start (measured within-hour scatter falls 14.49 -> 1.81 ppb over six
    # hours, monotonic), and the two-receiver run is a FLOOR measurement, so contamination
    # inflates it and makes the calibration look worse than it is. The cross-transmitter
    # differential hunts a parts-per-million effect and tolerates a warm dongle.
    plan = []
    for spec in a.dongles.split(","):
        ser, chans = spec.split(":")
        plan.append((ser, chans.split("/")))
    # RESOLVE BY SERIAL, never by index. Index order is not stable across replug -- index 0
    # used to be BBG2 and is now BBG0 -- and opening the wrong radio is a silent failure.
    from rtldirect import serial_of as _ser
    import ctypes as _ct
    _lib = _ct.CDLL("librtlsdr.so.0")
    _lib.rtlsdr_get_device_count.restype = _ct.c_uint32
    found = {}
    for i in range(_lib.rtlsdr_get_device_count()):
        try:
            found[_ser(i)] = i
        except Exception:
            pass
    print(f"  {len(found)} dongle(s): " + ", ".join(f"{k!r}@{v}" for k, v in found.items()))
    devs = []
    for ser, chans in plan:
        if ser not in found:
            sys.exit(f"  !! no dongle with serial {ser!r} -- refusing to guess.")
        devs.append({"serial": ser, "index": found[ser], "chans": chans})

    meta = {"cond": "_meta", "serial": a.serial, "rate": a.rate, "nsamp": a.nsamp,
            "gain": a.gain, "period": a.period, "hours": a.hours, "comb_hz": COMB_HZ,
            "nfft": nfft, "t0": time.time(),
            "plan": [{"serial": d["serial"], "chans": d["chans"]} for d in devs],
            "switch_h": a.switch_hours,
            "chain": "comb->13 dB pad; PPS->3dB pad; WILKINSON injector; ANTENNA fitted"}
    for d in devs:
        print(f"  {d['serial']} (index {d['index']}): "
              + " then ".join(f"ch{c}" for c in d["chans"]))
    print(f"  switch at {a.switch_hours:.1f} h; {a.hours:.1f} h total, "
          f"one pass per {a.period:.0f} s\n")

    t_end = time.time() + a.hours*3600
    t0 = time.time()
    n = ok = 0
    from radiolock import radio as _radio
    import contextlib
    with contextlib.ExitStack() as stack:
        for d in devs:
            stack.enter_context(_radio(a.who, f"combrun.py {a.hours:.1f} h overnight",
                                       resource=f"rtl={d['serial']}"))
        # DEFECT 2 -- LOCK WHAT YOU DEPEND ON, NOT WHAT YOU TOUCH. This run depends on the
        # comb for its whole length whether or not it armed it, and the comb is bench-wide:
        # it feeds every dongle at once. Taking only the rtl locks left it unprotected.
        # ⚠ DEPLOYMENT ORDERING: a peer working around this defect by holding "comb"
        # separately will already hold that flock, so this line makes combrun exit busy
        # against them. Land it coordinated with whoever runs next -- correct end state,
        # dangerous interval.
        if not a.no_comb_lock:
            stack.enter_context(_radio(a.who, "combrun.py depends on the comb",
                                       device="comb"))
        with open(a.out, "a") as fh:
            fh.write(json.dumps(meta) + "\n"); fh.flush()
            while time.time() < t_end:
                t_pass = time.time()
                elapsed_h = (time.time() - t0)/3600.0
                for d in devs:
                    ch = d["chans"][0] if (len(d["chans"]) == 1 or
                                           elapsed_h < a.switch_hours) else d["chans"][1]
                    tune, pilot = CH[ch]
                    try:
                        r = block(a, nfft, tune, pilot, index=d["index"])
                    except Exception as e:
                        r = {"t": time.time(), "clean": False, "why": f"exception: {e}"}
                    r["cond"] = "m"; r["chan"] = ch; r["serial"] = d["serial"]
                    r["pilot_nominal_hz"] = pilot
                    fh.write(json.dumps(r) + "\n"); fh.flush()
                    n += 1
                    if r.get("comb") and r["comb"].get("ppm") is not None \
                            and r.get("carrier_corrected_hz"):
                        ok += 1
                if n % 80 < len(devs):
                    try:
                        print(f"  [{n:6d}] {time.strftime('%H:%M:%S')} "
                              f"{elapsed_h:4.2f}h  {ok}/{n} usable", flush=True)
                    except Exception:
                        pass
                sleep = a.period - (time.time() - t_pass)
                if sleep > 0:
                    time.sleep(sleep)
    print(f"\n  {n} rows, {ok} usable -> {a.out}")


if __name__ == "__main__":
    # BEFORE main(), so --selftest takes no radio lock and touches no hardware.
    if "--selftest" in sys.argv:
        sys.exit(_selftest())
    main()
