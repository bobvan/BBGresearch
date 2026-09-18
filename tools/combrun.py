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
from rtldirect import Rtl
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


def clock_ratio(P, L, n, fc, rate, S_bins, b0_bins, binhz, nlines=41):
    """Separate the SAMPLE-CLOCK ratio from the LO offset by a two-parameter fit.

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
    found = []
    rs, ws, ns, fs, ks_used = [], [], [], [], []
    half = nlines//2
    for k in range(-half, half+1):
        f_coarse = fc + (b0_bins + k*S_bins)*binhz
        if not (fc - 0.45*rate < f_coarse < fc + 0.45*rate):
            continue
        pk = peak_at(P, L, n, fc, rate, f_coarse, 0.10*COMB_HZ)
        if pk is None or pk["snr_db"] < 6:
            continue
        if abs(pk["hz"] - f_coarse) > 0.25*COMB_HZ:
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
    k_ref, pk_ref = min(found, key=lambda t: abs(t[0]))
    n_ref = round(pk_ref["hz"]/COMB_HZ)
    if n_ref <= 0:
        return None
    for k, pk in found:
        nh = n_ref + (k - k_ref)
        ns.append(float(nh)); fs.append(pk["hz"]); ks_used.append(k)
        ws.append(10**(pk["snr_db"]/10.0))
        rs.append(nh*COMB_HZ/pk["hz"])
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
        return sl, ic, float(np.std(f_ - (sl*n_ + ic))), int(sel.sum())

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
        sd = float(np.std(res[keep]))
        if sd <= 0:
            break
        new = best_sel & (np.abs(res) < max(4.0*sd, 5.0))   # 5 Hz floor
        if new.sum() < 8 or (new == keep).all():
            break
        keep = new
    if slope is None or keep.sum() < 8:
        return None
    r_slope = COMB_HZ/slope
    resid = fs[keep] - (slope*ns[keep] + intercept)
    n_trimmed = int((~keep).sum())
    # the LO offset implied by the intercept, in Hz at the tuning
    lo_err = float(intercept - fc*(1.0 - 1.0/r_slope)) if r_slope else None
    return {"r": float(r_slope), "n_used": int(keep.sum()), "n_trimmed": n_trimmed,
            "parity": parity,
            "scatter_ppm": float(np.std(rs)*1e6),
            "sem_ppm": float(np.std(rs)/math.sqrt(len(rs))*1e6),
            "r_abs": float(np.sum(rs*ws)/np.sum(ws)),
            "fit_resid_hz": float(np.std(resid)),
            "lo_err_hz": lo_err}


def block(a, nfft, tune, carrier_hz):
    r = Rtl(0, rate=a.rate, freq=tune, direct=0, gain=a.gain)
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
        k_anchor = round((carrier_hz - (fc_a + b0*binhz)) / (S*binhz))
        f_anchor_pred = fc_a + (b0 + k_anchor*S)*binhz
        anchor = peak_at(Pz, Lz, nz, fc_a, rate_a, f_anchor_pred, 0.10*COMB_HZ)
        cr = clock_ratio(Pz, Lz, nz, fc_a, rate_a, S, b0, binhz)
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
                       "anchor_hz": (anchor or {}).get("hz"),
                       "anchor_snr_db": (anchor or {}).get("snr_db"),
                       "anchor_n": (round(anchor["hz"]*r_clock/COMB_HZ)
                                    if (anchor and r_clock) else None),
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channels", default="22:519.0e6:518.309441e6,26:543.0e6:542.309441e6",
                    help="chan:tune_hz:pilot_hz, comma separated. Blocks alternate between "
                         "them on ONE dongle. This costs nothing extra because a fresh "
                         "open+tune already happens every block, so the retune risk Survey "
                         "flagged is already being taken either way -- and 12/12 smoke "
                         "blocks were clean.")
    ap.add_argument("--serial", default="BBG0")
    ap.add_argument("--pn511", action="store_true",
                    help="also score PN511 field syncs per block (Survey's callable)")
    ap.add_argument("--search-hz", type=float, default=20e3)
    ap.add_argument("--rate", type=float, default=2.4e6)
    ap.add_argument("--nsamp", type=int, default=1 << 21)
    ap.add_argument("--gain", type=float, default=22.9)
    ap.add_argument("--period", type=float, default=10.0, help="seconds between blocks")
    ap.add_argument("--hours", type=float, default=8.0)
    ap.add_argument("-o", "--out", default="/home/bob/combrun.jsonl")
    a = ap.parse_args()
    nfft = 1 << 20
    if a.pn511 and not load_pn511():
        a.pn511 = False

    chans = []
    for spec in a.channels.split(","):
        ch, tu, pi = spec.split(":")
        chans.append({"chan": ch, "tune": float(tu), "pilot": float(pi)})
    meta = {"cond": "_meta", "channels": chans, "serial": a.serial,
            "rate": a.rate, "nsamp": a.nsamp, "gain": a.gain, "period": a.period,
            "hours": a.hours, "comb_hz": COMB_HZ, "nfft": nfft, "t0": time.time(),
            "chain": "comb->highpass no pad; PPS->3dB pad; resistive splitter; ANTENNA fitted"}
    for c in chans:
        print(f"  ch{c['chan']}: tune {c['tune']/1e6:.4f} MHz, pilot "
              f"{c['pilot']/1e6:.6f} MHz ({(c['pilot']-c['tune'])/1e3:+.1f} kHz off centre)")
    print(f"  {a.hours:.1f} h at one block per {a.period:.0f} s "
          f"= ~{int(a.hours*3600/a.period)} blocks\n")
    deadline = time.time() + a.hours*3600
    n = ok = 0
    with radio("caleb", f"combrun.py {a.hours:.1f} h comb-referenced run, ch"
                        + "/ch".join(c["chan"] for c in chans),
               resource=f"rtl={a.serial}"):
        with open(a.out, "a") as fh:
            fh.write(json.dumps(meta) + "\n"); fh.flush()
            while time.time() < deadline:
                t_start = time.time()
                ch = chans[n % len(chans)]
                try:
                    r = block(a, nfft, ch["tune"], ch["pilot"])
                except Exception as e:
                    r = {"t": time.time(), "clean": False, "why": f"exception: {e}"}
                r["cond"] = "m"; r["chan"] = ch["chan"]; r["serial"] = a.serial
                r["pilot_nominal_hz"] = ch["pilot"]
                fh.write(json.dumps(r) + "\n"); fh.flush()
                n += 1
                good = bool(r.get("comb") and r["comb"].get("fit_ok")
                            and r["comb"].get("ppm") is not None
                            and r.get("carrier") and r.get("carrier_corrected_hz"))
                if good:
                    ok += 1
                # A PROGRESS LINE MUST NEVER KILL THE RUN. The first launch died three
                # blocks in because ppm was None on a block with too few usable comb
                # lines and the format string could not take it -- the data was already
                # safely on disk, and a cosmetic print threw away seven hours.
                if n % 40 == 1:
                    try:
                        if good:
                            c = r["comb"]
                            pn = r.get("pn511")
                            pnstr = (f"pn511 {pn['best']:4.1f}s {pn['n_over']:2d}/{pn['n_slots']}"
                                     if pn else "pn511 -")
                            print(f"  [{n:5d}] {time.strftime('%H:%M:%S')} "
                                  f"ch{ch['chan']:>2s} ppm {c['ppm']:+8.3f} "
                                  f"+/-{c['r_sem_ppm']:.4f} lines {c['lines_used']:3d} "
                                  f"discrim {c['discriminant_db']:5.1f} "
                                  f"pilot {r['carrier']['snr_db']:5.1f}dB {pnstr}",
                                  flush=True)
                        else:
                            why = r.get("why") or ("no comb grid" if not r.get("comb")
                                                   else "comb fit not usable")
                            print(f"  [{n:5d}] {time.strftime('%H:%M:%S')} "
                                  f"ch{ch['chan']:>2s} unusable: {why}", flush=True)
                    except Exception as e:
                        print(f"  [{n:5d}] progress print failed: {e}", flush=True)
                sleep = a.period - (time.time() - t_start)
                if sleep > 0:
                    time.sleep(sleep)
    print(f"\n  {n} blocks, {ok} usable -> {a.out}")


if __name__ == "__main__":
    main()
