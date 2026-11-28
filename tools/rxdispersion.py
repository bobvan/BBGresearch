#!/usr/bin/env python3
"""rxdispersion -- does the receiver delay vary with frequency?

WHY IT MATTERS. `docs/design/network-observability.md` models an observation as
`z_ij = tx_i + path_ij + rx_j`, with rx_j ONE unknown per observer shared across every
transmitter it watches. That row structure is what makes the bipartite network solve work.
If rx varies with frequency, an observer watching an AM carrier and a UHF pilot has TWO
receiver delays, the row collapses, and the solve loses rank. The assumption was stated and
never tested; this tests it.

HOW. Every comb line is a Fourier component of the SAME PEROUT edge, so their phases are
aligned at the pulse. Measured at the receiver, phase advances linearly with frequency at a
rate equal to the chain's GROUP DELAY. Fit the slope across ~60 lines inside one capture
and you have the group delay in that band, with no absolute phase reference needed.

Compare that slope BETWEEN bands and you have the dispersion. Group delay is a local
derivative, so bands do not need phase continuity with each other -- which is what makes
this measurable at all across a 100:1 frequency range on a receiver that retunes.

WHAT IT COVERS AND WHAT IT DOES NOT. The comb reaches the receiver through the injector, so
this measures INJECTOR + RECEIVER together. A deployed clock's signal arrives through the
antenna instead. The receiver half is common to both and is the dominant suspect (filters,
ADC, decimation); the injector half is not, and a separate antenna-path measurement would
be needed to close that. Reported as a bound on rx dispersion, not as rx itself.
"""
import argparse, os, subprocess, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SD = os.path.join(HERE, "sdpout.py")


def line_spacing(perout_hz):
    """The comb's LINE SPACING is TWICE the PEROUT frequency, not equal to it.

    The i210 forces 50% duty -- `PTP_PEROUT_DUTY_CYCLE` returns EOPNOTSUPP -- and a 50%
    square wave has only ODD harmonics.  So a 32 kHz PEROUT puts lines at 32, 96, 160 kHz:
    spacing 64 kHz.  Analysing it on a 32 kHz grid is not merely wasteful, it is actively
    wrong: every even-harmonic window is EMPTY, so its argmax latches onto a neighbouring
    line's PM SIDEBAND (+-4.46 kHz, the SYSTIM 8 ns tick quantisation) and those junk
    picks drag the grid fit off the comb.  MEASURED on the bench 2026-09-22: fitting at
    32 kHz gave a residual of 9737 Hz and no usable line; at 64 kHz, 72 lines with uniform
    spacing, residual 0.034 Hz and a fitted 63999.9996 Hz.
    """
    # REGIME CAVEAT (Survey, 2026-09-24): 2x holds at HF only.  even/odd = |tan(pi*n*e)| with
    # our ~15 ppm duty error is -37 dB at n=312 (10 MHz) but -0.3 dB at n=16281 (521 MHz),
    # where the measured spacing is 32.000 kHz with no 64 kHz term.  This tool runs at HF, so
    # 2x is right HERE; do not lift this function into a VHF/UHF analysis.  GLOSSARY: Comb.
    return 2.0 * perout_hz


def arm_comb(on, hz=32000):
    """AD-HOC MODE ONLY (a host with no bbgld). 2026-11-06: the return code is now CHECKED -- an arm that failed silently
    is RULE 1's exact failure (an unarmed comb fits noise) -- and the tool refuses to run this at all on a host where bbgld
    owns the pins (--no-arm, the default whenever bbgld is active)."""
    a = ["sudo", "python3", SD, "/dev/ptp0"] + (
        ["perout", "--pin", "1", "--chan", "1", "--freq", str(int(hz)), "--align"]
        if on else ["off", "--pin", "1", "--chan", "1"])
    p = subprocess.run(a, capture_output=True, text=True)
    if p.returncode != 0:
        raise SystemExit(f"rxdispersion: comb {'arm' if on else 'off'} FAILED (rc {p.returncode}): {p.stderr.strip()[:200]}")
    time.sleep(1.0)


def bbgld_active():
    """Is bbgld holding this host's PHC (daemon mode)?  Then nothing ad-hoc may touch the pins (charter rules.md)."""
    p = subprocess.run(["systemctl", "is-active", "--quiet", "bbgld"], capture_output=True)
    return p.returncode == 0


def bbgld_state(log_glob="/var/lib/bbgld/extint-*.csv"):
    """bbgld's applied frequency adjustment and executive mode, from the last row of its newest EXTINT log (2026-11-14, the
    lead's review): the pins' sysfs strings are DRIVER state and cannot show a step in adj or a HOLDOVER, and f_m moves
    with adj. Returns {t, age_s, applied_ppb, exec_mode} or None (no log: not a bbgld host, or not readable)."""
    import glob as _g
    try:
        f = sorted(_g.glob(log_glob))[-1]
        with open(f, "rb") as fh:
            fh.seek(0, 2); fh.seek(max(0, fh.tell() - 4096)); last = fh.read().decode(errors="replace").strip().splitlines()[-1]
        c = last.split(",")
        return {"t": float(c[0]), "age_s": round(time.time() - float(c[0]), 1), "applied_ppb": float(c[4]), "exec_mode": c[7]}
    except Exception:
        return None


def pin_state():
    """RULE 1 step 3: record the pins beside the data (DRIVER state, not proof -- the RF coherence is the proof)."""
    out = {}
    for pin in ("SDP0", "SDP1", "SDP2", "SDP3"):
        try: out[pin] = open(f"/sys/class/ptp/ptp0/pins/{pin}").read().strip()
        except OSError: out[pin] = None
    return out


def group_delay(x, rate, fc, comb_hz, offset_hz, min_snr_db=10.0):
    """Fit comb-line phase vs frequency; the slope is the group delay."""
    n = x.size
    X = np.fft.fft(np.asarray(x, dtype=np.complex128) * np.hanning(n))
    df = rate / n
    P = np.abs(X) ** 2
    med = float(np.median(P))
    # comb lines sit at absolute multiples of comb_hz; in baseband that is offset by
    # (fc mod comb_hz). Walk out from there in both directions.
    # FIND THE LINES, DO NOT COMPUTE THEM. The RSPduo's LO offset was measured at
    # +0.9 Hz to -14.4 kHz (rspduo-clock-and-lo) -- up to HALF a comb spacing -- so line
    # positions derived from the REQUESTED tune frequency can be a whole bin family out.
    # The first version of this did exactly that and fitted phase to the wrong bins,
    # giving 5-radian residuals and group delays from -1484 to +4404 ns. Anchor on the
    # strongest line actually present, then step by comb_hz and take a local max.
    half = max(1, int(0.45 * comb_hz / df))
    lo_i, hi_i = int(0.05 * rate / df), int(0.42 * rate / df)
    anchor = lo_i + int(np.argmax(P[lo_i:hi_i]))
    step = comb_hz / df
    fr, ph, sn = [], [], []
    k0 = -int((anchor - lo_i) / step)
    for k in range(k0, int((hi_i - anchor) / step) + 1):
        idx = int(round(anchor + k * step))
        a_, b_ = max(idx - half, 1), min(idx + half + 1, P.size)
        if b_ - a_ < 3:
            continue
        j = a_ + int(np.argmax(P[a_:b_]))
        if 10 * np.log10(P[j] / med) > min_snr_db:
            fr.append(j * df); ph.append(np.angle(X[j])); sn.append(10 * np.log10(P[j] / med))
    if len(fr) < 8:
        return None
    fr = np.array(fr); ph = np.unwrap(np.array(ph))
    A = np.vstack([fr, np.ones_like(fr)]).T
    sol = np.linalg.lstsq(A, ph, rcond=None)[0]
    resid = ph - A @ sol
    tau_ns = -sol[0] / (2 * np.pi) * 1e9
    return {"n_lines": len(fr), "tau_ns": tau_ns,
            "resid_rad": float(np.std(resid)), "median_snr": float(np.median(sn))}


SPLIT_REJECT = {}
REJECT = {}     # why the last delay_xcorr returned None (2026-11-14, the lead: a reject must be data, not one line)


def delay_xcorr(x, rate, comb_hz, min_snr_db=6.0, fine=1501, flo=0.05, fhi=0.42, X=None):
    """Group delay by MATCHED FILTER, with no phase unwrapping anywhere.

    The comb IS a pulse train, so keeping only its line bins, flattening their magnitudes
    and inverse-transforming returns a train of impulses whose position is the chain delay.
    Unambiguous over one comb period -- 625 us at 1600 Hz, 31.25 us at 32 kHz -- far beyond
    any plausible receiver delay, so nothing has to be unwrapped.

    WHY THE SLOPE FIT FAILED AND WHY THIS SHOULD NOT. A slope fit needs the phases
    UNWRAPPED, so one mis-stepped line poisons every line above it and the error is
    unbounded. A matched filter SUMS the lines: a bad line contributes 1/N of noise and
    nothing else. That difference also predicts the symptom we saw -- residuals got WORSE
    with more integration, which noise cannot do but a progressive unwrap failure can.

    THREE THINGS HAVE TO BE RIGHT AND ONLY ONE IS OBVIOUS.

    1. Flatten the magnitudes.  The comb envelope is 1/f (measured 80-900 MHz), so without
       this the few strongest lines dominate and the "wideband" estimate is narrowband.

    2. FIT THE GRID, do not assume it.  The receiver's clock and the comb's clock differ,
       so in the receiver's timebase the spacing is comb_hz*(1+eps) and the whole comb is
       offset by the LO.  Assuming the nominal grid walks the assumed line away from the
       real one as |k| grows -- structured, worse with more bandwidth, and the leading
       suspect for the bench fit failures.  So the line frequencies are measured and then
       least-squares fitted to f_k = f0 + k*s, which absorbs both.

    3. CORRECT THE BIN PHASE.  A line almost never sits on a bin centre, and for a window
       symmetric about (n-1)/2 the DFT phase at the nearest bin is
           arg X[j] = phi + pi*delta*(n-1)/n,  delta = f/df - j
       (verified numerically to 1e-13 rad).  Skipping this term costs ~0.26 samples of
       delay -- 129 ns at 2.048 MS/s, which is the size of the effect being looked for, and
       it survives averaging because delta is a deterministic sawtooth in line index, not
       noise.  This is the same shape of error as the unwrap failure: it LOOKS like scatter
       and is not.
    """
    n = x.size if x is not None else X.size
    if X is None:
        X = np.fft.fft(np.asarray(x, dtype=np.complex128) * np.hanning(n))
    # WORK ON THE SHIFTED SPECTRUM so bin index maps monotonically to SIGNED frequency.
    # The capture is complex, so the negative baseband carries just as many comb lines as
    # the positive one; using only the positive half threw away half the RF span for no
    # reason.  Spanning both doubles the frequency lever inside a single capture, which
    # matters because every cross-capture comparison costs a time reference.
    Xs = np.fft.fftshift(X)
    half_n = n // 2
    df = rate / n
    P = np.abs(Xs) ** 2
    med = float(np.median(P))
    half = max(1, int(0.45 * comb_hz / df))
    lo_i = half_n + int(flo * rate / df)
    hi_i = half_n + int(fhi * rate / df)
    anchor = lo_i + int(np.argmax(P[lo_i:hi_i]))
    step = comb_hz / df
    ev_floor_db = 10 * np.log10(2 * np.log(max(3, 2 * half + 1)) / np.log(2))
    ks, js, fmeas = [], [], []
    snrs, n_win = [], 0
    REJECT.clear()
    for k in range(-int((anchor - lo_i) / step), int((hi_i - anchor) / step) + 1):
        c0 = int(round(anchor + k * step))
        a_, b_ = max(c0 - half, 2), min(c0 + half + 1, P.size - 2)
        if b_ - a_ < 3:
            continue
        j = a_ + int(np.argmax(P[a_:b_]))
        n_win += 1; snrs.append(10 * np.log10(P[j] / med))
        # THE THRESHOLD MUST KNOW HOW MANY BINS IT SEARCHED.  P[j] is a window MAXIMUM,
        # not a sample, so comparing it to the global median is an extreme-value test
        # wearing an SNR test's clothes.  For exponential noise the max of M bins already
        # sits 10log10(ln M / ln 2) above the median -- +8.2 dB at M=755 -- so a nominal
        # "3 dB" gate passed EVERY empty window, and those noise picks then dragged the
        # grid fit off the comb.  min_snr_db is therefore a margin above this floor.
        if 10 * np.log10(P[j] / med) <= min_snr_db + ev_floor_db:
            continue
        la, lb, lc = (np.log(np.abs(Xs[j + d]) + 1e-300) for d in (-1, 0, 1))
        den = la - 2 * lb + lc
        d = 0.5 * (la - lc) / den if den < 0 else 0.0     # dB-quadratic bin interpolator
        if abs(d) > 0.6:
            continue
        ks.append(k); js.append(j); fmeas.append((j + d - half_n) * df)
    REJECT.update(n_windows=n_win, n_over_threshold=len(ks), threshold_db=round(min_snr_db + ev_floor_db, 1),
                  median_window_snr_db=round(float(np.median(snrs)), 1) if snrs else None,
                  max_window_snr_db=round(float(np.max(snrs)), 1) if snrs else None)
    if len(ks) < 8:
        REJECT["stage"] = "too few windows over the extreme-value threshold"
        return None
    ks = np.asarray(ks, float); js = np.asarray(js, int); fmeas = np.asarray(fmeas)

    # (2) fit the grid the RECEIVER sees, absorbing clock ratio and LO offset.
    # REJECT OUTLIERS WHILE FITTING.  A search window holding no line still returns an
    # argmax, and a plain least-squares fit lets those few points drag the whole grid --
    # which then walks the model line away from the real one as |k| grows and destroys
    # every phase.  Seen: one bad run fitted 1597.25 Hz for a 1600 Hz comb, putting the
    # assumed frequency 326 BINS from the true one at the band edge.
    keep = np.ones(ks.size, bool)
    for _ in range(4):
        A = np.column_stack([np.ones(keep.sum()), ks[keep]])
        (f0, spacing), *_ = np.linalg.lstsq(A, fmeas[keep], rcond=None)
        r = fmeas - (f0 + spacing * ks)
        new_keep = np.abs(r) < max(0.2 * abs(spacing), 4 * np.median(np.abs(r[keep])) + 1e-9)
        if new_keep.sum() < 8 or (new_keep == keep).all():
            break
        keep = new_keep
    ks, js, fmeas = ks[keep], js[keep], fmeas[keep]
    f = f0 + spacing * ks
    grid_resid_hz = float(np.std(fmeas - f))
    good = np.abs(f / df - (js - half_n)) < 0.6        # model must still point at its own bin
    if good.sum() < 8:
        REJECT.update(stage="grid fit: too few lines left pointing at their own bin", n_kept=int(keep.sum()), n_good=int(good.sum()),
                      grid_resid_hz=round(grid_resid_hz, 3))
        return None
    ks, js, fmeas, f = ks[good], js[good], fmeas[good], f[good]

    # (3) phase at the true line frequency, not at the bin centre
    delta = f / df - (js - half_n)
    phi = np.angle(Xs[js]) - np.pi * delta * (n - 1) / n
    Yv = np.exp(1j * phi)

    # SCAN ONE WHOLE COMB PERIOD DIRECTLY.  The earlier version took an IFFT and folded
    # it into one period to stack the repeats, which is where the last bug lived: the fold
    # binned a non-integer period to integer samples, so the wrap bin collected two slices
    # and sometimes outscored the real peak.  There is no need for any of it -- the
    # correlation is a sum over a few hundred lines, so it can simply be EVALUATED at every
    # offset in one period.  Cost is lines x points, which is milliseconds, and it removes
    # the FFT grid from the answer entirely.
    period = 1.0 / spacing
    npts = int(min(200000, max(4096, 4 * period * rate)))
    ts = np.linspace(0.0, period, npts, endpoint=False)
    cc = np.abs(np.exp(2j * np.pi * np.outer(ts, f)) @ Yv)
    t0 = float(ts[int(np.argmax(cc))])

    # FINE: shrink onto the peak.  Parabolic interpolation is not usable here -- across the
    # full comb the peak is about one SAMPLE wide, and a parabola through three points of a
    # 1-sample peak is good to maybe 0.1 sample (49 ns at 2.048 MS/s), which is the size of
    # the effect being looked for.
    span = 2.0 * (ts[1] - ts[0])
    for _ in range(3):
        tf = t0 + np.linspace(-span, span, fine)
        cf = np.abs(np.exp(2j * np.pi * np.outer(tf, f)) @ Yv)
        t0 = float(tf[int(np.argmax(cf))])
        span = 3.0 * (tf[1] - tf[0])
    cc = cf
    period = 1.0 / spacing
    tau = t0 % period
    if tau > period / 2:
        tau -= period
    return {"n_lines": len(ks), "tau_ns": tau * 1e9, "period_us": period * 1e6,
            "ev_floor_db": ev_floor_db,
            "spacing_hz": float(spacing), "spacing_ppm": (spacing / comb_hz - 1) * 1e6,
            "grid_resid_hz": grid_resid_hz, "f_mean_hz": float(np.mean(f)),
            "coherence": float(np.max(cc)) / len(ks)}


def delay_split(x, rate, comb_hz, min_snr_db=6.0, guard=0.02):
    """Dispersion WITHIN one capture: delay of the upper comb half minus the lower half.

    THIS IS THE ONLY FORM OF THE MEASUREMENT AN UNTIMESTAMPED RECEIVER CAN SUPPORT, and
    that is not a detail -- it is the whole reason the previous approach could not work.
    The RSPduo reports `Timestamps: NO`, so the absolute start time of each capture is
    unknown.  An unknown start t0 adds to every delay in that capture equally, so a tau
    compared BETWEEN two captures carries a nuisance offset spread uniformly over a whole
    comb period: +-15.6 us at 32 kHz, +-312 us at 1600 Hz.  Any real receiver dispersion is
    ns-to-us.  The nuisance is three to five orders of magnitude larger than the signal, so
    band-to-band comparison on this receiver is not a hard measurement, it is an
    unobservable one -- no estimator, however good, recovers it.

    Splitting the comb inside ONE capture removes t0 by subtraction, because both halves
    share it exactly.  What survives is d(tau) across the split, which is dispersion.

    The cost is bandwidth: each half has half the lines, so each peak is twice as wide.
    The gain is that the answer means something.
    """
    n = x.size
    X = np.fft.fft(np.asarray(x, dtype=np.complex128) * np.hanning(n))
    lo = delay_xcorr(None, rate, comb_hz, min_snr_db, flo=-0.42, fhi=-guard, X=X); rej_lo = dict(REJECT)
    hi = delay_xcorr(None, rate, comb_hz, min_snr_db, flo=guard, fhi=0.42, X=X); rej_hi = dict(REJECT)
    if lo is None or hi is None:
        SPLIT_REJECT.clear(); SPLIT_REJECT.update(lo=None if lo is not None else rej_lo, hi=None if hi is not None else rej_hi)
        return None
    period = 1e9 / comb_hz
    d = (hi["tau_ns"] - lo["tau_ns"] + period / 2) % period - period / 2
    df = hi["f_mean_hz"] - lo["f_mean_hz"]
    return {"d_tau_ns": d, "lo": lo, "hi": hi, "df_hz": df,
            "slope_ns_per_mhz": d / (df / 1e6),
            "coherence": min(lo["coherence"], hi["coherence"])}


def _selftest_split():
    """Can it see a dispersion that IS there, and report zero when it is not?

    The injected quantity is a GROUP delay slope, written as a quadratic phase.  Writing it
    instead as a frequency-dependent phase delay -- the obvious-looking way -- makes the
    truth value wrong by exactly 2x, because group delay is d(f*tau_phase)/df and picks up
    the tau term twice.  The first version of this control had that error and blamed the
    estimator for it.
    """
    rate, comb, n = 2.048e6, 32000.0, 1 << 19
    ok = True
    print(f"    {'injected':>18} {'recovered':>18} {'d_tau ns':>10} {'lever MHz':>10} {'coh':>6}")
    # the lever is now the WHOLE complex band, not half of it
    for g_ns_mhz in (0.0, 50.0, -200.0):
        g_si = g_ns_mhz * 1e-9 / 1e6                 # seconds of delay per Hz
        t = np.arange(n) / rate
        ks = np.arange(-int(0.40 * rate / comb), int(0.40 * rate / comb) + 1)
        f = ks * comb + 137.0
        keep = (np.abs(f) > 0.06 * rate) & (np.abs(f) < 0.41 * rate)
        f = f[keep]
        f0 = 0.0                                   # baseband centre, now that both signs are used
        # phase = -2pi[ f*tau0 + g/2*(f-f0)^2 ]  ->  group delay tau0 + g*(f-f0)
        ph = -2 * np.pi * (f * 1200e-9 + 0.5 * g_si * (f - f0) ** 2)
        amp = 1.0 / (1.0 + np.abs(ks[keep]) * 0.02)
        x = np.zeros(n, dtype=complex)
        for i0 in range(0, n, 1 << 16):
            sl = slice(i0, min(i0 + (1 << 16), n))
            x[sl] = np.exp(2j * np.pi * np.outer(t[sl], f) + 1j * ph) @ amp
        rng = np.random.default_rng(3)
        x += (rng.standard_normal(n) + 1j * rng.standard_normal(n)) * 0.05 * np.abs(x).std()
        r = delay_split(x, rate, comb, min_snr_db=3.0)
        if r is None:
            print(f"    {g_ns_mhz:12.1f} ns/MHz  NO FIT"); ok = False; continue
        err = r["slope_ns_per_mhz"] - g_ns_mhz
        good = abs(err) < max(6.0, 0.10 * abs(g_ns_mhz))
        ok &= good
        print(f"    {g_ns_mhz:12.1f} ns/MHz {r['slope_ns_per_mhz']:12.1f} ns/MHz "
              f"{r['d_tau_ns']:10.1f} {r['df_hz']/1e6:10.3f} {r['coherence']:6.3f}"
              f"  {'OK' if good else 'FAIL'}")
    print("  " + ("split selftest PASSED" if ok else "split selftest FAILED"))
    return ok


def _synth_comb(rate, comb_hz, n, tau_ns, ppm=0.0, lo_hz=0.0, noise=0.0, seed=1):
    """Synthetic comb with a DELAY and, deliberately, a CLOCK-RATIO error.

    The ratio is the point.  The slope fit degraded with longer captures, which noise
    cannot do, so the standing suspect is the comb and the receiver running on different
    clocks -- and a control that omits the suspected cause cannot clear the method of it.
    `lo_hz` additionally moves the comb off the assumed grid, the other standing suspect.
    """
    scale = 1.0 + ppm * 1e-6
    ks = np.arange(-int(0.40 * rate / comb_hz), int(0.40 * rate / comb_hz) + 1)
    f = (ks * comb_hz + lo_hz) * scale
    keep = (np.abs(f) > 0.06 * rate) & (np.abs(f) < 0.41 * rate)
    f = f[keep]
    amp = 1.0 / (1.0 + np.abs(ks[keep]) * 0.02)          # the measured 1/f-ish envelope
    t = np.arange(n) / rate
    x = np.zeros(n, dtype=complex)
    for i0 in range(0, n, 1 << 16):                       # chunked: the full outer product
        sl = slice(i0, min(i0 + (1 << 16), n))            # would be tens of GB
        x[sl] = np.exp(2j * np.pi * np.outer(t[sl] - tau_ns * 1e-9, f)) @ amp
    if noise:
        rng = np.random.default_rng(seed)
        x += (rng.standard_normal(n) + 1j * rng.standard_normal(n)) * noise * np.abs(x).std()
    return x


def _selftest_xcorr():
    """FAIL FIRST -- and fail on the mechanisms actually suspected, not just on noise."""
    ok = True
    cases = [
        # rate,  comb,     n,     tau_ns,  ppm,  lo_hz, noise, label
        (250e3, 1600.0, 1 << 17,      0.0,  0.0,    0.0, 0.05, "zero"),
        (250e3, 1600.0, 1 << 17,   1200.0,  0.0,    0.0, 0.05, "plain delay"),
        (250e3, 1600.0, 1 << 17, -45000.0,  0.0,    0.0, 0.05, "large negative"),
        (250e3, 1600.0, 1 << 17,   1200.0,  1.0,    0.0, 0.05, "clock ratio 1 ppm"),
        (250e3, 1600.0, 1 << 17,   1200.0, 20.0,    0.0, 0.05, "clock ratio 20 ppm"),
        (250e3, 1600.0, 1 << 17,   1200.0,  1.0,  137.0, 0.05, "ratio + off-grid LO"),
        (250e3, 1600.0, 1 << 17,   1200.0,  1.0,  137.0, 0.3, "ratio + LO + noise"),
        (250e3, 1600.0, 1 << 17, 143000.0,  1.0,  137.0, 0.1, "the 143 us we saw"),
        (2.048e6, 1600.0, 1 << 19, 1200.0,  1.0,  137.0, 0.1, "AT THE REAL RATE"),
        (2.048e6, 32000.0, 1 << 19, 1200.0, 1.0,  137.0, 0.1, "at 32 kHz comb"),
    ]
    print(f"    {'case':>22} {'inject ns':>10} {'recovered':>11} {'err ns':>9} {'lines':>6}")
    for rate, comb, n, tau, ppm, lo, nf, label in cases:
        x = _synth_comb(rate, comb, n, tau, ppm=ppm, lo_hz=lo, noise=nf)
        g = delay_xcorr(x, rate, comb, min_snr_db=3.0)
        if g is None:
            print(f"    {label:>22} {tau:10.1f} {'NO FIT':>11}"); ok = False; continue
        period = 1e9 / comb
        err = (g["tau_ns"] - tau + period / 2) % period - period / 2
        good = abs(err) < 50.0
        ok &= good
        print(f"    {label:>22} {tau:10.1f} {g['tau_ns']:11.1f} {err:+9.1f} "
              f"{g['n_lines']:6d}  {'OK' if good else 'FAIL'}")
    # NEGATIVE CONTROLS.  A control that only ever passes has not been shown to be able
    # to fail, and this estimator ALWAYS returns a peak -- an argmax over one period cannot
    # decline.  So the question is whether `coherence` separates a real comb from no comb.
    rng = np.random.default_rng(11)
    rate, comb, n = 250e3, 1600.0, 1 << 17
    negs = []
    x = (rng.standard_normal(n) + 1j * rng.standard_normal(n))
    negs.append(("pure noise, no comb", delay_xcorr(x, rate, comb, min_snr_db=3.0)))
    x = _synth_comb(rate, comb, n, 1200.0, noise=0.05)
    X = np.fft.fft(x)
    X *= np.exp(2j * np.pi * rng.random(n))           # comb present, phases destroyed
    negs.append(("comb, phases scrambled", delay_xcorr(np.fft.ifft(X), rate, comb, min_snr_db=3.0)))
    for label, g in negs:
        coh = None if g is None else g["coherence"]
        shown = "NO FIT" if g is None else f"coh {coh:.3f}"
        bad = (g is not None) and coh > 0.5
        ok &= not bad
        print(f"    {label:>22} {'':10} {shown:>11} {'':9} {'':6}  "
              f"{'LEAKS' if bad else 'rejected'}")
    print("  " + ("xcorr selftest PASSED" if ok else "xcorr selftest FAILED"))
    return ok


def _selftest():
    """FAIL FIRST: recover a KNOWN delay from a synthetic comb before trusting a real one.

    Unwrapping caps the measurable delay at half a cycle per line: |2*pi*comb_hz*tau| < pi,
    i.e. tau < 1/(2*comb_hz) = 15.6 us at 32 kHz. Beyond that the fit aliases silently.
    """
    rate, comb, n = 2.048e6, 32000.0, 1 << 21
    t = np.arange(n) / rate
    ok = True
    for tau_ns in (0.0, 120.0, -450.0, 3000.0):
        x = np.zeros(n, dtype=complex)
        for k in range(-27, 28):                      # comb lines around baseband
            f = k * comb + 7000.0                     # 7 kHz LO offset, deliberately
            x += np.exp(2j * np.pi * f * (t - tau_ns * 1e-9))
        g = group_delay(x, rate, 10e6, comb, 0.0, min_snr_db=3.0)
        err = g["tau_ns"] - tau_ns
        good = abs(err) < 1.0 and g["resid_rad"] < 0.05
        ok &= good
        print(f"    injected {tau_ns:+8.1f} ns -> recovered {g['tau_ns']:+8.1f} "
              f"({err:+.2f}), {g['n_lines']} lines, resid {g['resid_rad']:.4f} rad "
              f"{'OK' if good else 'FAIL'}")
    print("  " + ("selftest PASSED" if ok else "selftest FAILED -- do not trust the bench run"))
    return ok


def fs_type(path):
    """Filesystem type of the mount holding `path` (longest /proc/mounts prefix), or None."""
    path = os.path.realpath(path); best, typ = "", None
    try:
        for ln in open("/proc/mounts"):
            f = ln.split()
            if len(f) >= 3 and (path == f[1] or path.startswith(f[1].rstrip("/") + "/")) and len(f[1]) > len(best):
                best, typ = f[1], f[2]
    except OSError:
        return None
    return typ


def save_raw(dirpath, x, meta, secs=None):
    """Write one capture as int16 interleaved I/Q (.npy) plus a JSON sidecar; return bytes written.

    The X310 streams sc16 on the wire and UHD scales it to fc32 by 1/32768, so round(x*32768) back to int16 is LOSSLESS
    and half the size of complex64. The sidecar carries the whole operating point (tune, LO/DSP split, rate, gain,
    antenna, adj, mode, pins, settle, position since retune, the capture report): a raw file is the artefact that
    outlives the session, so everything needed to re-analyse it must be inside it (CLAUDE.md, *write a gate*)."""
    import json
    n = len(x) if not secs else min(len(x), int(round(meta["rate"] * secs)))
    q = np.empty((n, 2), np.int16)
    q[:, 0] = np.clip(np.round(x[:n].real * 32768.0), -32768, 32767)
    q[:, 1] = np.clip(np.round(x[:n].imag * 32768.0), -32768, 32767)
    stem = os.path.join(dirpath, meta["stem"])
    np.save(stem + ".npy", q)
    meta = dict(meta, n_samples=n, format="int16 interleaved I,Q; fc32 = int16/32768", file=os.path.basename(stem) + ".npy")
    with open(stem + ".json", "w") as fh:
        json.dump(meta, fh, indent=1, default=str)
    return q.nbytes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bands", default="1e6,3e6,10e6,30e6")
    ap.add_argument("--rate", type=float, default=2.048e6)
    ap.add_argument("--bandwidth", type=float, default=1.536e6)
    ap.add_argument("--secs", type=float, default=1.0)
    ap.add_argument("--comb-hz", type=float, default=32000.0)
    ap.add_argument("--offset", type=float, default=0.0)
    ap.add_argument("--ifgr", type=float, default=40.0)
    ap.add_argument("--antenna", default="Tuner 1 50 ohm",
                    help="RSPduo tuner, or X310 BasicRX port (A = RX-A)")
    ap.add_argument("--min-snr", type=float, default=8.0,
                    help="per-line SNR floor; weak lines carry random phase")
    ap.add_argument("--min-coh", type=float, default=0.5,
                    help="reject a band whose matched-filter peak is not coherent; the "
                         "peak quality IS the result, and an argmax cannot decline")
    ap.add_argument("--radio", default="rspduo", choices=["rspduo", "x310"])
    ap.add_argument("--addr", default="192.168.10.2")
    ap.add_argument("--subdev", default="Basic",
                    help="X310 RX subdev match; Basic RX is LO-FREE, so a retune cannot "
                         "land the LO on a new arbitrary phase and fake a delay change")
    ap.add_argument("--arm", action="store_true",
                    help="AD-HOC MODE, explicit (2026-11-14, the lead's review): this run arms the comb, releases it for the "
                         "comb-OFF control and re-arms it. REFUSED if bbgld is active OR SDP1 already reads PEROUT (someone "
                         "established it). Without --arm the tool is in DAEMON MODE: it never touches a pin and refuses "
                         "unless SDP1 reads PEROUT; the comb-OFF control is then manual (--control-only, cable off)")
    ap.add_argument("--no-arm", action="store_true", help="accepted for compatibility; daemon mode is now the default")
    ap.add_argument("--bulk", type=int, default=1 << 20,
                    help="X310 receive straight into the output array in calls of this many samples (0 = per-packet). "
                         "The per-packet loop lost samples at 12.5 MS/s on MadHat (the lead, 2026-11-13)")
    ap.add_argument("--control-only", action="store_true",
                    help="one capture at the first band, labelled COMB DISCONNECTED: run it with the comb cable OFF at the "
                         "receiver; it must give NO coherent peak (RULE 1's negative half, done by hand in daemon mode)")
    ap.add_argument("--reps", type=int, default=1, help="captures per band (the 09-22 table used 3)")
    ap.add_argument("--settle-s", default="0",
                    help="seconds to wait after a RETUNE before the first capture there; a comma list (e.g. 0,10) is "
                         "cycled per VISIT TO EACH TUNE, not per retune, so every tune gets every settle value even when "
                         "the band count is even (an alternation per retune would alias onto alternate bands). The "
                         "band x settle cells are printed at the end; look for a zero (2026-11-15, the 50 MHz first-capture "
                         "pattern)")
    ap.add_argument("--save-raw", default=None, metavar="DIR",
                    help="save raw IQ (int16, lossless from sc16) plus a JSON operating-point sidecar for the first "
                         "--save-raw-n captures after every retune, rejected captures INCLUDED. DIR must be tmpfs "
                         "(/dev/shm): a Pi's SD budget is 0.2 MB/s and 1 s at 12.5 MS/s is 50 MB; copy it off afterwards")
    ap.add_argument("--save-raw-n", type=int, default=1, help="captures to save after each retune (default 1)")
    ap.add_argument("--save-raw-secs", type=float, default=None, help="save only the first S seconds of each capture")
    ap.add_argument("--save-raw-max-mb", type=float, default=4000.0, help="stop saving (not capturing) past this total")
    ap.add_argument("--save-raw-any-fs", action="store_true", help="allow a non-tmpfs DIR (never on a Pi's SD card)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        a_ok = _selftest()
        print("  --- matched filter ---")
        b_ok = _selftest_xcorr()
        print("  --- within-capture dispersion ---")
        c_ok = _selftest_split()
        sys.exit(0 if (a_ok and b_ok and c_ok) else 1)

    import numpy as np
    from radiolock import radio
    bands = [float(b) for b in a.bands.split(",")]
    settles = [float(v) for v in str(a.settle_s).split(",")]
    if any(v < 0 for v in settles):
        raise SystemExit("rxdispersion: --settle-s must be >= 0")
    if a.save_raw:
        os.makedirs(a.save_raw, exist_ok=True)
        ft = fs_type(a.save_raw)
        if ft != "tmpfs" and not a.save_raw_any_fs:
            raise SystemExit(f"rxdispersion: --save-raw {a.save_raw} is on '{ft}', not tmpfs: refusing (SD write budget). "
                             "Use /dev/shm/..., or --save-raw-any-fs on a host with no SD card")
        print(f"  saving raw: first {a.save_raw_n} capture(s) after each retune -> {a.save_raw} ({ft}), "
              f"cap {a.save_raw_max_mb:.0f} MB")
    x310 = a.radio == "x310"

    if x310:
        import x310cap
    else:
        import rspcap
    print(f"  PEROUT {a.comb_hz/1000:g} kHz -> LINE SPACING {line_spacing(a.comb_hz)/1000:g} kHz "
          f"(50% duty, odd harmonics only), {a.rate/1e6:.3f} MS/s, {a.secs}s/band, radio={a.radio}")
    print("  WITHIN-CAPTURE split (upper comb half - lower half) is valid on any receiver:")
    print("  an unknown capture start adds equally to both halves and cancels exactly.")
    if x310:
        print("  ABSOLUTE tau is ALSO valid here, because the X310 timestamps sample 0 in")
        print("  its own PPS-disciplined time.  Both it and the comb are locked to the same")
        print("  M600, so the epoch offset between them is CONSTANT and cancels when bands")
        print("  are differenced -- that, not the shared 10 MHz, is why this receiver can")
        print("  answer the question at all.")
    else:
        print("  ABSOLUTE tau is NOT valid on this receiver (Timestamps: NO) -- the")
        print("  band-to-band column is omitted rather than printed and disbelieved.")
    print(f"  {'tune':>10} {'lines lo/hi':>12} {'d_tau ns':>10} {'lever MHz':>10} "
          f"{'ns/MHz':>9} {'coh':>6} {'abs tau ns':>12}")

    out = []
    dev = "usrp" if x310 else "rspduo"
    # FAIL CLOSED (2026-11-14, the lead's review of 4e41762): the old guard armed whenever `systemctl is-active bbgld`
    # returned non-zero -- a renamed unit, no systemctl, or bbgld mid-restart all read as "no daemon", and the dangerous
    # branch was the DEFAULT. Now arming needs an explicit --arm, and --arm is refused if bbgld is active OR the comb is
    # already established on SDP1. The default touches no pin.
    pins = pin_state()
    sdp1_perout = str(pins.get("SDP1", "")).split()[:1] == ["2"]
    if a.arm:
        if bbgld_active():
            raise SystemExit("rxdispersion: --arm refused: bbgld is active on this host (it owns the pins)")
        if sdp1_perout:
            raise SystemExit(f"rxdispersion: --arm refused: SDP1 already reads PEROUT ({pins.get('SDP1')}): someone "
                             "established the comb; use daemon mode (no --arm)")
    a.no_arm = not a.arm
    print(f"  pins at start: {pins}  ({'DAEMON mode: comb as bbgld established it' if a.no_arm else 'AD-HOC mode: this run arms the comb'})")
    if a.no_arm and not sdp1_perout:
        raise SystemExit(f"rxdispersion: daemon mode but SDP1 is not PEROUT ({pins.get('SDP1')}): the comb is not established -- refusing")
    st0 = bbgld_state()
    print(f"  bbgld at start: {st0}")
    with radio("rxdisp", what="receiver dispersion via comb-line phase", device=dev), \
         radio("rxdisp", what="comb in use (read-only in daemon mode)" if a.no_arm else "comb on/off (bench-wide)", device="comb"):
        if not a.no_arm:
            arm_comb(True, int(a.comb_hz))
        r = None
        if x310:
            r = x310cap.X310(addr=f"addr={a.addr}", rate=a.rate, freq=bands[0],
                             gain_reduction=a.ifgr, subdev_match=a.subdev,
                             antenna=a.antenna)
            # USE THE RATE THE HARDWARE RETURNED.  The X310 divides a 200 MHz master
            # clock by an integer, so a requested 2.048 MS/s becomes something else and
            # the analysis would fit the comb grid against a rate the receiver never
            # used -- which looks exactly like a clock-ratio error and is one.
            if abs(r.rate - a.rate) > 1.0:
                print(f"  rate snapped: asked {a.rate:.1f}, hardware gives {r.rate:.1f}")
            a.rate = r.rate
            print(f"  {r.subdev} ant={r.antenna} clk={r.clock_source}/"
                  f"{r.time_source} ref_locked={r.ref_locked}")
        if a.control_only:
            seq = [None]
        elif a.no_arm:
            seq = [b for b in bands for _ in range(max(1, a.reps))]      # no automatic control: it is --control-only, by hand
        else:
            seq = [b for b in bands for _ in range(max(1, a.reps))] + [None]
        prev_tune, t_tune, pos = None, None, 0
        visits, cells, raw_bytes, run_tag = {}, {}, 0, time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        for fc in seq:                            # None = the comb-OFF control, LAST
            if fc is None:
                # RULE 1, the negative half: prove the answer came from the COMB.  Run the
                # control LAST and once -- toggling the comb moves its epoch, which would
                # shift every band relative to the others if it were done in between.
                if a.no_arm:
                    fc, label = bands[0], "COMB DISC."      # the cable is off at the receiver; the pin is untouched
                else:
                    arm_comb(False, int(a.comb_hz))
                    fc, label = bands[0], "COMB OFF"
            else:
                label = f"{fc/1e6:.3f}M"
            try:
                if x310:
                    # set_freq_CHECKED: a retuning loop that trusts the readback attaches
                    # its numbers to a frequency the hardware may not be at, silently. The
                    # X310's readback is the true LO so this passes, but the guard is the
                    # rule (Caleb, 2026-09-24: the Cloud-IQ's getFrequency LAGS per retune
                    # and a loop on it computed a whole bogus e-vs-n law before the tune was
                    # ever confirmed). Any receiver wired in here later inherits the check.
                    fcr = r.set_freq_checked(fc)
                else:
                    rr = rspcap.Rsp(devargs="driver=sdrplay,mode=ST", rate=a.rate, freq=fc,
                                    bandwidth=a.bandwidth, antenna=a.antenna,
                                    ifgr=a.ifgr, rfgr=0.0, agc=False)
                    r, fcr = rr, rr.freq
            except Exception as e:
                print(f"  {label:>10}  open/tune failed: {str(e)[:48]}"); continue
            if fc != prev_tune or not x310:       # the RSPduo path reopens per capture: every capture is a retune
                k = visits.get(fc, 0); visits[fc] = k + 1
                settle = settles[k % len(settles)]
                if settle > 0:
                    time.sleep(settle)
                prev_tune, t_tune, pos = fc, time.time() - settle, 0
            pos += 1
            cells[(label, settle)] = cells.get((label, settle), 0) + 1
            t_since = time.time() - t_tune
            x, rep = (r.capture(int(a.rate * a.secs), bulk=(a.bulk or None)) if x310 else r.capture(int(a.rate * a.secs)))
            stc = bbgld_state()
            tune = getattr(r, "tune", None) if x310 else None
            tune_s = (f"  LO {tune['actual_rf_hz']/1e6:.3f} + DSP {tune['actual_dsp_hz']/1e6:+.3f} MHz" if tune else "")
            mode_flag = "" if not stc or stc.get("exec_mode") in (None, "LOCKED") else f"  [bbgld {stc.get('exec_mode')}: comb rate not steady]"
            if not x310:
                del r; r = None
            pos_s = f"  pos {pos} settle {settle:g}s t+{t_since:.1f}s"
            if x is None or not rep.get("clean"):
                print(f"  {label:>10}  capture not clean: {str(rep)[:60]}" + pos_s); continue
            if a.save_raw and pos <= a.save_raw_n:
                if raw_bytes / 1e6 >= a.save_raw_max_mb:
                    pos_s += "  [raw NOT saved: cap reached]"
                else:
                    stem = f"rxdisp_{run_tag}_{label.replace('.', 'p')}_v{visits[fc]}_pos{pos}"
                    meta = {"stem": stem, "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "label": label,
                            "fc_requested_hz": fc, "fc_readback_hz": fcr, "tune": tune, "rate": a.rate, "secs": a.secs,
                            "radio": a.radio, "subdev": a.subdev, "antenna": a.antenna, "ifgr": a.ifgr,
                            "comb_hz": a.comb_hz, "pins": pins, "bbgld": stc, "settle_s": settle, "pos": pos,
                            "t_since_tune_s": t_since, "visit": visits[fc],
                            "report": {k_: v for k_, v in rep.items() if k_ not in ("errors",)}, "argv": sys.argv}
                    raw_bytes += save_raw(a.save_raw, x, meta, a.save_raw_secs)
                    pos_s += f"  raw {stem}"
            spacing_hz = line_spacing(a.comb_hz)
            g = delay_split(x, a.rate, spacing_hz, min_snr_db=a.min_snr)
            if g is None:
                why = "; ".join(f"{half}: {v}" for half, v in SPLIT_REJECT.items() if v)
                print(f"  {label:>10}  too few comb lines above threshold  [{why}]" + (f"  adj {stc['applied_ppb']:.1f} ppb" if stc else "")
                      + tune_s + f"  recv {rep.get('recv_mode')}" + pos_s); continue
            # ABSOLUTE tau needs the sample-0 epoch.  Referencing the peak to the start of
            # the capture and calling it absolute is the exact error this whole tool was
            # rebuilt to avoid, so it is computed only when the epoch is actually there.
            # GUARD ON REFERENCED, NOT ON PRESENT. 2026-09-24: the original test was
            # `if t0 is None`, i.e. does the value EXIST -- and it always did, because
            # x310cap never called set_time_next_pps and t0_secs was seconds since device
            # creation. Reducing that mod the comb period produced a confident absolute
            # phase from an epoch referenced to nothing. The comment above says absolute
            # tau needs the sample-0 epoch and the code then checked the wrong property of
            # it, which is the failure this guard exists to make impossible.
            t0 = rep.get("t0_secs")
            referenced = rep.get("time_referenced")
            if referenced is None and t0 is not None:
                referenced = t0 > 1e8      # older captures predate the flag
            period_ns = 1e9 / spacing_hz
            if t0 is None or not referenced:
                abs_ns, abs_s = None, ("n/a" if t0 is None else "UNREFERENCED")
            else:
                whole = delay_xcorr(x, a.rate, spacing_hz, min_snr_db=a.min_snr)
                abs_ns = ((t0 * 1e9 + whole["tau_ns"]) % period_ns) if whole else None
                abs_s = "n/a" if abs_ns is None else f"{abs_ns:12.1f}"
            ok = g["coherence"] >= a.min_coh
            note = "" if ok else f"REJECTED: coherence {g['coherence']:.3f} < {a.min_coh}"
            if label in ("COMB OFF", "COMB DISC."):
                note = ("CONTROL LEAKS -- the signal is not the comb" if ok
                        else "control clean (no coherent peak without the comb)")
            elif ok:
                out.append((fcr, g, abs_ns))
            print(f"  {label:>10} {g['lo']['n_lines']:5d}/{g['hi']['n_lines']:<6d} "
                  f"{g['d_tau_ns']:10.1f} {g['df_hz']/1e6:10.3f} "
                  f"{g['slope_ns_per_mhz']:9.1f} {g['coherence']:6.3f} {abs_s:>12}  {note}"
                  + (f"  adj {stc['applied_ppb']:.1f} ppb" if stc else "") + tune_s + f"  recv {rep.get('recv_mode')}" + mode_flag + pos_s)
        if len(settles) > 1:                     # print the DESIGN MATRIX and look for a zero (CLAUDE.md, *interleave*)
            labs = sorted({l for l, _ in cells}); print("  band x settle cells (captures):")
            for l in labs:
                row = [cells.get((l, s_), 0) for s_ in settles]
                print(f"    {l:>10} " + " ".join(f"{s_:g}s:{c}" for s_, c in zip(settles, row)) + ("   <-- EMPTY CELL" if 0 in row else ""))
        if a.save_raw:
            print(f"  raw saved: {raw_bytes/1e6:.0f} MB in {a.save_raw}  (copy to gt /home, then delete from tmpfs)")
        if not a.no_arm:
            arm_comb(True, int(a.comb_hz))       # ad-hoc mode restores the comb it released for the control
        else:
            end = pin_state()                     # daemon mode touched nothing; say so, and catch anyone who did
            print(f"  pins at end:   {end}" + ("" if end == pins else "   <-- CHANGED during the run: results suspect"))
            st1 = bbgld_state()
            print(f"  bbgld at end:  {st1}")
            if st0 and st1 and abs(st1["applied_ppb"] - st0["applied_ppb"]) > 1000.0:
                print("  <-- bbgld's applied adj moved by more than 1 ppm during the run: f_m moved with it; check for a slew")
    if not out:
        print("\n  NO band produced a coherent split.  rx dispersion is UNMEASURED,")
        print("  not measured-as-zero.")
        return
    sl = [g["slope_ns_per_mhz"] for _, g, _ in out]
    print(f"\n  WITHIN-capture dispersion, {len(out)} tune point(s): "
          f"{np.mean(sl):+.1f} ns/MHz (spread {max(sl)-min(sl):.1f})")
    absv = [t for _, _, t in out if t is not None]
    if len(absv) >= 2:
        period_ns = 1e9 / line_spacing(a.comb_hz)
        ref = absv[0]
        rel = [((t - ref + period_ns / 2) % period_ns) - period_ns / 2 for t in absv]
        print(f"  BETWEEN-capture tau vs the first band: "
              f"{', '.join(f'{v:+.1f}' for v in rel)} ns")
        print(f"  spread {max(rel)-min(rel):.1f} ns across "
              f"{min(f for f,_,_ in out)/1e6:.1f}-{max(f for f,_,_ in out)/1e6:.1f} MHz")
    print("  rx CONSTANT across frequency -> the bipartite row structure holds and one")
    print("  rx_j per observer is enough.  rx VARYING -> rx_j must be split per band,")
    print("  which costs rank in the network solve.")


if __name__ == "__main__":
    main()
