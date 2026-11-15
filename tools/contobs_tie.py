#!/usr/bin/env python3
"""contobs_tie -- the PHC tie of one HF epoch, as a function (Survey's tie5.py, 2026-10-16, ported for the live logger by
the lead, 2026-10-18).

WHY LIVE.  run5 kept every epoch's raw (4.1 of 5.8 GB per host in 8 h) only so tie5 could run offline.  A standing run
cannot afford that, so the logger computes the same row at each epoch's end, in a worker process, and keeps the full
epoch raw only 1 in K -- enough to re-run tie5 on a sample and check the live rows against it.

THE MEASUREMENT (unchanged from tie5).  Comb: 32 kHz PEROUT, odd harmonics n*32 kHz (spacing 64 kHz).  At a reference
sample i_ref the line phases follow
    phi_n = const + s*2*pi*f_n*tau,   tau = (PHC time of i_ref) - (comb epoch)  mod P = 1/64 kHz = 15.625 us
(s = +-1, the spectrum orientation, fixed by the within-epoch chunk-to-chunk advance against the pilot's eps).  tau from a
1 ns grid search, then a weighted LSQ refinement on the residuals; the same per chunk, so the internal scatter is
measured.  SDP0: the envelope folded on 1 s at 2-sample resolution -> transition sample.

Differences from tie5, all deliberate:
  * eps comes from the CALLER per epoch (the pilot NCO's current value), not once from meta.json: a standing run lasts
    days and the dongle crystal moves ppm with temperature.
  * the orientation s is a RECORDED CONSTANT passed in (Survey, 2026-10-18): run5 chose s = +1 on every shard at both
    sites.  The advance test cannot decide it near eps = 0 -- the alternative is always the exact negative of the measured
    advance, so the choice rests on the SIGN of pred = -T_chunk*eps alone (NewHat's margin was ~210 ns against +-30 ns
    mismatch) -- so it runs per row as a CHECK: s_check = "agree" / "disagree" when |pred| >= PRED_FLOOR_NS, else
    "undecidable".  A disagree is a code-drift tell (librtlsdr build, an I/Q swap in the load), not physics: change notice.
    With s_sign=None (offline use only) a row whose pred is under the floor is refused rather than decided.
  * a row is returned rather than written, and a too-short epoch returns {"skip": reason}.

  contobs_tie.py --selftest
"""
import numpy as np

F0 = 32000.0                    # PEROUT frequency, Hz (line spacing is 2*F0: odd harmonics only)
P = 1 / (2 * F0)                # comb cell, 15.625 us
HALF_SPAN = 27                  # harmonics either side of the tune: +-0.86 MHz at 30.048 MHz
PRED_FLOOR_NS = 100.0           # |pred| per chunk below which the orientation check cannot decide (mismatch seen: +-30 ns)


def harmonics(fc):
    n0 = int(round(fc / F0))
    return n0, np.array([n for n in range(n0 - HALF_SPAN, n0 + HALF_SPAN + 1) if n % 2 == 1 and n != n0])


def _bb(n, fc, fs, eps, d0=0.0):
    return (n * F0 / (1 + eps) - fc) + d0           # baseband Hz in dongle time, plus the tuner/LO offset d0


def _lines(x, iref, ns, fc, fs, eps, d0):
    """Complex amplitude of each line, phase referenced to sample iref (Hann window).  The phase argument is reduced mod 1
    cycle in float64 before the complex64 exp, so float32 never sees a large phase."""
    i = np.arange(x.size, dtype=np.float64) - iref; xw = x * np.hanning(x.size).astype(np.float32)
    out = []
    for n in ns:
        cyc = (_bb(n, fc, fs, eps, d0) / fs) * i; cyc -= np.floor(cyc)
        out.append(np.dot(xw, np.exp(-2j * np.pi * cyc.astype(np.float32)).astype(np.complex64)))
    return np.array(out, dtype=np.complex128)


def _solve_tau(z, s, ns, n0):
    fn = (ns - n0) * F0; ph = np.angle(z); a = np.abs(z); w = a ** 2
    taus = np.arange(0, P, 1e-9)
    S = np.abs((w[None, :] * np.exp(1j * (ph[None, :] - s * 2 * np.pi * fn[None, :] * taus[:, None]))).sum(1))
    t0 = taus[np.argmax(S)]
    r = np.angle(np.exp(1j * (ph - s * 2 * np.pi * fn * t0))); r = r - np.angle(np.sum(w * np.exp(1j * r)))
    A = np.c_[np.ones_like(fn), s * 2 * np.pi * fn]; W = np.sqrt(w)
    c, *_ = np.linalg.lstsq(A * W[:, None], r * W, rcond=None)
    res = r - A @ c
    return (t0 + c[1]) % P, float(np.sqrt(np.sum(w * res ** 2) / np.sum(w)))


def _find_d0(x, ns, fc, fs, ch, eps):
    X = np.fft.fft(x[:ch] * np.hanning(ch)); fr = np.fft.fftfreq(ch, 1 / fs); P2 = np.abs(X) ** 2
    ds = []
    for n in ns:
        f = _bb(n, fc, fs, eps); k = (fr > f - 3000) & (fr < f + 3000); j = np.where(k)[0][np.argmax(P2[k])]; ds.append(fr[j] - f)
    ds = np.array(ds); return float(np.median(ds)), float(np.std(ds))


def _refine_d0(x, iref, ns, fc, fs, eps, d0_raw, span=1.2, step=0.05, B=2048):
    """d0 at the PEAK OF TOTAL LINE POWER sum|z|^2 over the whole epoch (Survey, 2026-10-18): _find_d0's argmax on ONE chunk
    sits on 1.95 Hz bins and lands up to ~0.6 Hz off, and tau is first-order sensitive to d0 on this signal (~10 ns/Hz on a
    NewHat run5 epoch, 1-2 on MadHat), so a coarse d0 made the tie depend on eps by 2-6 ns.  Each line is mixed down ONCE and
    summed in B-sample blocks; a d0 shift is then a common rotation per block (a 1 Hz shift moves <= pi*B/fs = 0.003 rad
    within a block).  Grid d0_raw +- span at step, then a parabola through the best three.  Returns (d0_ref, edge): edge is
    True when the argmax sits at either end of the grid, i.e. the peak may lie outside it (Survey's review: a clipped edge
    otherwise returns a plausible wrong d0 with no flag)."""
    i = np.arange(x.size, dtype=np.float64) - iref; xw = x * np.hanning(x.size).astype(np.float32)
    nb = x.size // B; tb = (np.arange(nb) * B + B / 2 - iref) / fs
    Y = np.empty((len(ns), nb), np.complex128)
    for q, n in enumerate(ns):
        cyc = (_bb(n, fc, fs, eps, d0_raw) / fs) * i; cyc -= np.floor(cyc)
        Y[q] = (xw * np.exp(-2j * np.pi * cyc.astype(np.float32)).astype(np.complex64))[:nb * B].reshape(nb, B).sum(1)
    g = np.arange(-span, span + step / 2, step)
    S = (np.abs(Y @ np.exp(-2j * np.pi * g[None, :] * tb[:, None])) ** 2).sum(0)
    k0 = int(np.argmax(S)); edge = k0 in (0, g.size - 1)
    k = int(np.clip(k0, 1, g.size - 2)); a, b, c = S[k - 1], S[k], S[k + 1]
    den = a - 2 * b + c; off = 0.5 * (a - c) / den if den != 0 else 0.0
    return float(d0_raw + g[k] + float(np.clip(off, -1, 1)) * step), edge


def _refine_d0_checked(x, iref, ns, fc, fs, eps, d0_raw):
    """_refine_d0 at +-1.2 Hz; on an edge, ONCE more at +-4 Hz (coarser step).  Returns (d0, edge) with edge True only if the
    wide grid also peaks at its edge -- the caller must then fail the tie, not use d0."""
    d0, edge = _refine_d0(x, iref, ns, fc, fs, eps, d0_raw)
    if edge: d0, edge = _refine_d0(x, iref, ns, fc, fs, eps, d0_raw, span=4.0, step=0.1)
    return d0, edge


def chunk_taus(get, nch, fs, ch, fc, eps, s_sign, d0=None):
    """tau of EVERY chunk, each referenced to its own centre, unwrapped about the first.  get(k) returns chunk k as complex64,
    so only ONE chunk is in memory at a time (NewHat has 2 GB; the whole-epoch array cost ~270 MB).  Returns (taus_s, d0)."""
    n0, ns = harmonics(fc)
    if d0 is None:
        x0 = get(0); d0, _ = _find_d0(x0, ns, fc, fs, ch, eps); d0, _ = _refine_d0_checked(x0, ch // 2, ns, fc, fs, eps, d0)
    tc = np.array([_solve_tau(_lines(get(k), ch // 2, ns, fc, fs, eps, d0), s_sign, ns, n0)[0] for k in range(nch)])
    return np.unwrap(tc * 2 * np.pi / P) * P / (2 * np.pi), d0


def best_window(get, nch, fs, ch, fc, eps, s_sign, w=4):
    """A DIAGNOSTIC, NEVER THE PRIMARY TIE (Survey, 10-18: choosing the window by its own line residual and then gating on that
    residual makes the gate measure nothing; the primary is the fixed window, contobs.TIE_K0).  Origin (the lead, 2026-10-18,
    from the first v6 trial on MadHat).  The trial's live tie took the LAST 4
    all-HF chunks and failed the gate (chunk_dev to 92 ns), while chunks 0-9 of the SAME epoch, rerun offline, tied to
    <= 0.25 ns: something disturbs part of an epoch (lead suspect: NANO1's own bbgld captures retuning to 30.048 MHz on
    the shared Wilkinson every 30 s -- unproven).  So: per-chunk taus for every all-HF chunk, then the w consecutive chunks
    whose taus sit closest to a straight line (min of max |residual|).  Every window's figure is returned, so the choice is
    data, not a verdict.  Returns (k0, per-window max |residual| in ns, per-chunk taus in ns)."""
    tc, d0 = chunk_taus(get, nch, fs, ch, fc, eps, s_sign); t = (np.arange(tc.size) * ch + ch // 2) / fs
    score = []
    for k in range(tc.size - w + 1):
        c = np.polyfit(t[k:k + w], tc[k:k + w], 1); score.append(float(np.max(np.abs(tc[k:k + w] - np.polyval(c, t[k:k + w]))) * 1e9))
    return int(np.argmin(score)), score, [round(float(v) * 1e9, 3) for v in tc]


def _rise_threshold(prof, NB):
    """tie5's coarse edge: 200-bin circular boxcar, median threshold, first low->high crossing.  Returns the profile bin of
    the edge (boxcar centre, i.e. index + 100), or None."""
    sm = np.convolve(np.r_[prof, prof[:200]], np.ones(200) / 200, 'valid')[:NB]
    hi = sm > np.median(sm); edges = np.where(np.diff(hi.astype(int)) != 0)[0]
    rise = [int(e) for e in edges if not hi[e] and hi[(e + 1) % NB]]
    return (rise[0] + 100) % NB if rise else None


STEP_T_MIN = 8.0     # step height / its standard error.  ~560 splits are searched, and the max of that many noise t-values is
                     # ~3.5-4, so a gate at 3 would pass EMPTY profiles (CLAUDE.md: a threshold must know how many bins it searched)


def sdp0_edge(x, fs, eps, B=2, half_w=300):
    """The SDP0 transition in an epoch: the step in comb LEVEL that SDP0's state imposes (an envelope step, NOT a timed PPS
    impulse), located on the envelope folded over the PHC SECOND.  Returns {"rise": samples from x[0] to the first rising
    edge (float) or None, "sigma": its 1-sigma in samples, "nominal": tie5's nominal-1 s answer for A/B}, or None if the
    epoch is shorter than one second.

    FIXED 2026-11-09 (Caleb; found by Survey from run5 and the live rows): tie5 and contobs_tie folded on NOMINAL 1 s
    (int(fs) samples).  The PHC second lasts fs*(1+eps) dongle samples, with eps this file's convention (positive = the
    dongle runs FAST; the same eps as pred = -(ch/fs)*eps above).  So every later second landed eps*fs samples off the
    first, which smeared a 2 s epoch by ~1-3 us at the run's ppm-level eps.  Measured on 941 NewHat live ties: sd 1.64 us,
    max 7.48 us against the 7.81 us half-cell.  The fold now uses the eps-corrected period, and the edge is the least-squares
    two-level split around tie5's coarse edge rather than the median threshold, with the split's own 1-sigma interval
    (where SSE rises by one noise variance), floored at the bin's quantisation B/sqrt(12).  contrast_db is the step's height
    (high/low power): the per-tie-dongle condition the continuous arm needs, and the TELL of a wrong fold, which splits one
    step into one half-height step per second -- the split then picks one of them, so a wrong fold shows in the contrast
    at least as surely as in the position.
    ABSENCE IS LOUD: a profile with no significant step (step_t < STEP_T_MIN) returns rise None, never a fitted noise edge.
    TWO GATES, NOT ONE: step_t >= STEP_T_MIN is DETECTION only.  LOCATION is sigma = sqrt(26)*var/delta^2 (change-point theory,
    Monte-Carlo-checked); at step_t ~8 about 45 % of edges land > 4 bins out, so a consumer that needs the cell gates on sigma.
    ⚠ THE OBSERVABLE IS BENCH-ERA (Hardy, via the lead, 2026-11-09).  The level step exists because SDP0's state loads the
    I210-T1's resistive combiner (GLOSSARY delta, two-state).  Rev A specifies the comb level INDEPENDENT of PPS state to
    <= 0.01 dB (delta <= 20 ps), so on the HAT this step vanishes, and this function will then return rise None with a
    ~0 dB contrast -- by design, not by fault.  The durable observable is the PPS edge's OWN broadband transient: fold the
    epoch at the COMB period (31.25 us) to get the comb's template, subtract it, and time the residual impulse.  [D] At HF
    a single edge carries roughly +8 dB over noise (comb ~+56 dB-Hz spread over 64,000 edges/s, more if the PPS pad is
    lighter than the comb's), so it is plausible but UNVALIDATED: try it on run5's kept epochs before trusting it.  The swap
    point is the PROFILE: everything from the coarse edge down works on any profile with one rising transition per second.
    WHICH eps: the fold needs the PHC second in dongle samples, i.e. dongle against PHC.  The caller's eps is the pilot NCO's,
    dongle against STATION.  They differ by the station's rate and, in HOLDOVER, the PHC's drift: <= ~50 ppb (11-08), which
    over a few-second fold is <= ~0.2 ns.  So the pilot eps is right here; do NOT 'correct' it to the PHC's adj."""
    p = np.abs(x).astype(np.float64) ** 2; nb = p.size // B
    if nb == 0: return None
    env = p[:nb * B].reshape(nb, B).mean(1)
    per = fs * (1.0 + eps) / B                          # the PHC second, in envelope bins (non-integer)
    if nb < per: return None
    NB = int(round(per)); use = int(np.floor(nb / per) * per)
    j = np.arange(use, dtype=np.float64)
    idx = np.minimum((np.mod((j + 0.5) / per, 1.0) * NB).astype(np.int64), NB - 1)
    cnt = np.bincount(idx, minlength=NB); prof = np.bincount(idx, env[:use], minlength=NB) / np.maximum(cnt, 1)
    # tie5's answer (nominal fold), kept beside the new one so the live rows show the change
    NBn = int(fs) // B; kn = nb // NBn * NBn
    nominal = None
    if kn >= NBn:
        rn = _rise_threshold(env[:kn].reshape(-1, NBn).mean(0), NBn)
        nominal = None if rn is None else rn * B
    # REMOVE THE COMB's own envelope structure before fitting the step (2026-11-09, found by the tie selftest): the comb lines
    # beat in |x|^2 at the comb cell (15.625 us), and since the comb is locked to the PHC it is STATIONARY in this fold, so it
    # does not average out and swamps a fit at 2-sample resolution (step_t 1.7 vs 10.6 without the comb).  tie5 hid it under
    # a 390 us boxcar.  Here: the profile's mean at each phase WITHIN a comb cell is subtracted (the step adds the same offset
    # to every within-cell phase over a whole second, so it survives untouched).
    cell = fs * (1.0 + eps) / (2 * F0) / B                # one comb cell in envelope bins (~16)
    ncb = max(int(round(cell)), 1)
    sub = np.minimum((np.mod(np.arange(NB) / cell, 1.0) * ncb).astype(np.int64), ncb - 1)
    tmpl = np.bincount(sub, prof, minlength=ncb) / np.maximum(np.bincount(sub, minlength=ncb), 1)
    prof = prof - tmpl[sub] + tmpl.mean()
    c = _rise_threshold(prof, NB)
    if c is None: return {"rise": None, "sigma": None, "nominal": nominal, "contrast_db": None, "step_t": None, "observable": "envelope-level-step"}
    w = prof[(c + np.arange(-half_w, half_w)) % NB]; n = w.size
    cs = np.r_[0.0, np.cumsum(w)]; cs2 = np.r_[0.0, np.cumsum(w * w)]
    m = np.arange(20, n - 20)                            # split before window index m: [0, m) low, [m, n) high
    sl = cs2[m] - cs[m] ** 2 / m; sr = (cs2[n] - cs2[m]) - (cs[n] - cs[m]) ** 2 / (n - m)
    sse = sl + sr; k = int(np.argmin(sse))
    lo = cs[m[k]] / m[k]; hi = (cs[n] - cs[m[k]]) / (n - m[k])
    var = sse[k] / (n - 3)
    step_t = float((hi - lo) / np.sqrt(var * (1.0 / m[k] + 1.0 / (n - m[k])))) if var > 0 else float('inf')
    if hi <= lo or step_t < STEP_T_MIN:                  # no significant RISING step: the observable is absent, say so
        return {"rise": None, "sigma": None, "nominal": nominal, "contrast_db": None, "step_t": step_t,
                "observable": "envelope-level-step"}
    # LOCATION 1-sigma: sqrt(26)*var/delta^2 bins -- the least-squares change point of one step in white noise scatters as
    # the argmax of a two-sided Brownian motion with drift (Stryhn's variance 26, in units of (sigma/delta)^2).  Checked by
    # Monte Carlo 2026-11-09 (600 bins, 3000 trials): 11.6/5.0/2.3/0.57 predicted vs 13.3/5.5/2.3/0.51 bins observed at
    # delta/sigma 0.65/1.0/1.5/3.0.  A Delta-chi2 = 1 interval (the first version) understated it ~10x near the gate.
    # DETECTION (step_t >= 8) and LOCATION (sigma) are different gates: at step_t ~8, 45 % of edges land > 4 bins out, so a
    # consumer that needs the cell must gate on sigma, not on step_t.  Floored at the bin's quantisation 1/sqrt(12).
    sig_bins = max(np.sqrt(26.0) * var / (hi - lo) ** 2, 1.0 / np.sqrt(12.0)) if hi > lo else None
    edge_bin = (c - half_w + m[k]) % NB                  # first HIGH bin = the boundary
    # contrast LOCAL to the edge (+-20 bins = +-40 samples): a wrong fold leaves a half-height step there, while a whole-window
    # mean would dilute that (the two half-steps sit ~eps*fs apart, inside the window)
    loc_lo = float(w[max(m[k] - 20, 0):m[k]].mean()); loc_hi = float(w[m[k]:m[k] + 20].mean())
    return {"rise": edge_bin / NB * per * B, "sigma": sig_bins / NB * per * B, "nominal": nominal,
            "contrast_db": float(10 * np.log10(loc_hi / loc_lo)) if loc_lo > 0 and loc_hi > 0 else None,
            "step_t": step_t, "observable": "envelope-level-step"}


def tie_epoch(x, start, fs, ch, fc, eps, s_sign=None):
    """x: the epoch's ALL-HF chunks, contiguous, complex64 scaled as tie5's (the u8 offset removed; the scale is irrelevant).
    start: global sample index of x[0].  ch: chunk length.  eps: the dongle's scale error (fraction) now.  s_sign: the run's
    orientation, or None on the first epoch.  Returns (row, s_sign)."""
    nch = x.size // ch
    if nch < 4: return {"skip": f"{nch} all-HF chunks (< 4)", "n0": int(start)}, s_sign
    x = x[:nch * ch]; L = x.size; iref = L // 2
    n0, ns = harmonics(fc)
    d0_raw, d0_sd = _find_d0(x, ns, fc, fs, ch, eps)
    d0, d0_edge = _refine_d0_checked(x, iref, ns, fc, fs, eps, d0_raw)   # Survey 10-18: the coarse d0 leaked eps into tau
    z = _lines(x, iref, ns, fc, fs, eps, d0)
    # DETECTION stays at the coarse d0: d0_ref MAXIMISES line power, so on noise it selects a noise peak and lifts snr/nlines
    # (fired 2026-10-18: contobs's no-comb selftest read 1 line, median +3.6 dB).  The refined d0 is for timing only.
    z_det = _lines(x, iref, ns, fc, fs, eps, d0_raw) if d0 != d0_raw else z
    snr = 20 * np.log10(np.abs(z_det) / np.median(np.abs(_lines(x, iref, ns, fc, fs, eps, d0_raw + 20000.0))))   # off-grid control
    cc = [_lines(x[k * ch:(k + 1) * ch], ch // 2, ns, fc, fs, eps, d0) for k in range(nch)]
    pred = -(ch / fs) * eps; adv_by = {}
    for s_ in (1, -1):
        tc_ = np.unwrap(np.array([_solve_tau(q, s_, ns, n0)[0] for q in cc]) * 2 * np.pi / P) * P / (2 * np.pi)
        adv_by[s_] = float(np.mean(np.diff(tc_)))
    s_pref = min((1, -1), key=lambda q: abs(adv_by[q] - pred))
    decidable = abs(pred) * 1e9 >= PRED_FLOOR_NS
    first = s_sign is None
    if first:
        if not decidable: return {"skip": f"orientation undecidable: |pred| {abs(pred) * 1e9:.1f} ns < {PRED_FLOOR_NS}", "n0": int(start)}, None
        s_sign = s_pref
    tc = np.unwrap(np.array([_solve_tau(q, s_sign, ns, n0)[0] for q in cc]) * 2 * np.pi / P) * P / (2 * np.pi)
    tcen = (np.arange(nch) * ch + ch // 2) / fs
    adv, c0 = np.polyfit(tcen, tc, 1)
    tau, rms = _solve_tau(z, s_sign, ns, n0)
    dc = tc - np.polyval([adv, c0], tcen)
    tau_ext = np.polyval([adv, c0], iref / fs) % P
    ed = sdp0_edge(x, fs, eps)
    rise_s = None if ed is None else (-1 if ed["rise"] is None else int(start + round(ed["rise"])))
    row = dict(n0=int(start), nch=int(nch), iref=int(start + iref), tau_ns=float(tau * 1e9), rms_rad=rms,
               chunk_dev_ns=[round(float(v) * 1e9, 3) for v in dc], tau_ext_ns=float(tau_ext * 1e9), eps_tie_ppm=float(-adv * 1e6),
               eps_used_ppm=float(eps * 1e6), d0_hz=d0, d0_raw_hz=d0_raw, d0_ref_hz=d0, d0_edge=bool(d0_edge), d0_sd=d0_sd, snr_med_db=float(np.median(snr)), nlines=int((snr > 10).sum()),
               sdp0_rise_sample=rise_s, s=int(s_sign), s_first=bool(first),
               sdp0_rise_sigma_ns=None if not ed or ed["sigma"] is None else round(ed["sigma"] / fs * 1e9, 1),
               sdp0_rise_sample_nominal=None if not ed else (-1 if ed["nominal"] is None else int(start + ed["nominal"])),
               sdp0_fold="eps", sdp0_step_t=None if not ed or ed.get("step_t") is None else round(ed["step_t"], 1),
               sdp0_observable=None if not ed else ed.get("observable"), sdp0_contrast_db=None if not ed or ed.get("contrast_db") is None else round(ed["contrast_db"], 2),
               adv_ns={str(q): round(v * 1e9, 3) for q, v in adv_by.items()}, adv_pred_ns=round(pred * 1e9, 3))
    row["s_check"] = ("agree" if s_pref == s_sign else "disagree") if decidable else "undecidable"
    if decidable and s_pref != s_sign: row["s_disagree"] = 1
    return row, s_sign


def _selftest_fold():
    """FIRES (2026-11-09): the SDP0 step repeats every PHC second = fs*(1+eps) dongle samples.  At eps = +-25 ppm the
    eps-corrected fold must put the edge within 1 us (~2 samples, the 2-sample bin's limit) with sigma < 1 us; folding
    with the WRONG SIGN of eps, or on NOMINAL 1 s (tie5's fold, kept as `nominal`), must miss by > 5 us.  The large eps is
    deliberate: at NewHat's small eps a sign error barely smears, so a test there would pass the bug silently (Survey)."""
    rng = np.random.default_rng(11); fs = 2048000.0; L = 4 * (1 << 20); res = {}
    for eps_t in (+25e-6, -25e-6):
        Ps = fs * (1 + eps_t); rise_t = 700000.3
        i = np.arange(L, dtype=np.float64)
        level = np.where(np.mod(i - rise_t, Ps) < Ps / 2, 1.5, 1.0)          # high for the half-second after each rise
        x = (np.sqrt(level) * (1 + 0.05 * (rng.normal(size=L) + 1j * rng.normal(size=L)))).astype(np.complex64)
        good = sdp0_edge(x, fs, eps_t); bad = sdp0_edge(x, fs, -eps_t)
        e_good = (good["rise"] - rise_t) / fs * 1e6; e_bad = (bad["rise"] - rise_t) / fs * 1e6
        e_nom = (good["nominal"] - rise_t) / fs * 1e6
        xg = 10 ** (good["contrast_db"] / 10) - 1; xb = 10 ** (bad["contrast_db"] / 10) - 1   # excess step height, linear
        assert abs(e_good) < 1.0 and good["sigma"] / fs * 1e6 < 1.0 and abs(xg - 0.5) < 0.05, (eps_t, e_good, good)
        # a wrong fold splits the step: the split picks one half-step (position may survive) but the height HALVES
        assert abs(e_bad) > 5.0 or xb < 0.75 * xg, ("wrong-sign fold not detected", eps_t, e_bad, xb, xg)
        assert abs(e_nom) > 5.0, ("tie5's nominal fold + threshold should miss", eps_t, e_nom)
        res[eps_t] = (e_good, good["sigma"] / fs * 1e6, e_bad, xb / xg, e_nom)
    short = sdp0_edge(np.ones(int(0.5 * fs), np.complex64), fs, 0.0); assert short is None
    # ABSENCE (the HAT case): no level step at all -> rise None, never a fitted noise edge.  FIRED: without the step_t gate the
    # least-squares split returns a rising "edge" on pure noise about half the time
    flat = (1 + 0.05 * (rng.normal(size=L) + 1j * rng.normal(size=L))).astype(np.complex64)
    nz = sdp0_edge(flat, fs, 3e-6); assert nz is not None and nz["rise"] is None and (nz["step_t"] is None or nz["step_t"] < STEP_T_MIN), nz
    print("  fold: " + "; ".join(f"eps {k*1e6:+.0f} ppm: eps fold {v[0]:+.2f} us (sigma {v[1]:.2f}); wrong sign {v[2]:+.1f} us with "
                                 f"step height x{v[3]:.2f}; tie5 nominal fold {v[4]:+.1f} us" for k, v in res.items()) + "   PASS")


def _selftest():
    _selftest_fold()
    """A synthetic epoch with a KNOWN tau: odd comb lines rotating at their baseband frequency in dongle time (so the
    chunk-to-chunk advance is the physical -T*eps), a tuner offset d0, noise and an SDP0-like envelope step.  Fires: tau
    within 0.5 ns at two taus, s = +1 found, the eps the tie implies within 0.02 ppm of truth, the within-epoch chunk
    scatter < 1 ns, and the WRONG s passed in kept and flagged s_disagree.
    NOT TESTED HERE: a run whose data prefers s = -1.  This synthetic is non-inverted by construction, and how a real
    s = -1 arises was not modelled; the s = -1 path is validated only by matching tie5's rows on run5's picked epochs."""
    rng = np.random.default_rng(7); fs = 2048000.0; ch = 1 << 20; fc = 30.048e6; nch = 4; L = nch * ch
    n0, ns = harmonics(fc); eps = -3.2e-6; d0 = 37.9
    out = {}
    for s_true in (1,):
        for tau_true in (3.21e-6, 11.987e-6):
            i = np.arange(L, dtype=np.float64); start = 123456789
            x = (rng.normal(size=L) + 1j * rng.normal(size=L)) * 0.3
            for n in ns:
                fb = _bb(n, fc, fs, eps, d0); fn = (n - n0) * F0
                # (convention, corrected 2026-11-09: positive eps = FAST dongle, so PHC time of sample (start+j) is tau_true +
                # (j - iref)/(fs*(1+eps)) past a comb epoch -- _bb DIVIDES by (1+eps) and pred = -(ch/fs)*eps); line phase at iref is
                # s*2*pi*fn*tau plus a common term, rotating at the line's baseband frequency
                ph0 = s_true * 2 * np.pi * fn * tau_true + 0.4
                cyc = (fb / fs) * (i - L // 2); cyc -= np.floor(cyc)
                x += 0.05 * np.exp(1j * (2 * np.pi * cyc + ph0))
            # SDP0 step, 1 Hz of PHC time.  2026-11-09: this 5 % step is UNDETECTABLE against these in-phase comb lines (step_t
            # ~1), and the old assertion only checked that SOME rise came back: tie5's threshold returned sample 5,208 against a
            # true 523,997 (253 ms off) and passed.  The invariant asserted below is the one that matters: NEVER a confident wrong
            # edge -- absent, or within 3 sigma.  (A stronger step here pulls d0 onto its own 1 Hz AM sideband and breaks the d0
            # retry below: a real-data hazard too, if a bench's SDP0 level step is large.)  Detection and position: _selftest_fold.
            x *= np.where(((i + 500000) % (fs * (1 + eps))) < fs * (1 + eps) / 2, 1.0, 1.05)
            x = x.astype(np.complex64)
            row, s = tie_epoch(x, start, fs, ch, fc, eps)
            err = (row["tau_ns"] - tau_true * 1e9 + P * 5e8) % (P * 1e9) - P * 5e8
            assert s == s_true, (s, s_true, row["adv_ns"], row["adv_pred_ns"])
            assert abs(err) < 0.5, (tau_true, row["tau_ns"], err)
            assert abs(row["eps_tie_ppm"] - eps * 1e6) < 0.02, row["eps_tie_ppm"]
            assert max(abs(v) for v in row["chunk_dev_ns"]) < 1.0, row["chunk_dev_ns"]
            assert row["nlines"] == len(ns), row
            rise_true = (fs * (1 + eps) / 2 - 500000) % (fs * (1 + eps))
            if row["sdp0_rise_sample"] not in (None, -1):                      # if it claims an edge, the edge must be RIGHT
                sig_s = row["sdp0_rise_sigma_ns"] * 1e-9 * fs
                assert abs(row["sdp0_rise_sample"] - start - rise_true) <= max(3 * sig_s, 2.5), (row["sdp0_rise_sample"] - start, rise_true, sig_s)
            else:
                assert row["sdp0_step_t"] is None or row["sdp0_step_t"] < STEP_T_MIN, row
            assert abs(row["d0_ref_hz"] - d0) < 0.05, (row["d0_raw_hz"], row["d0_ref_hz"], d0)
            # FIRE the refinement: the coarse median happens to land close here, so hand it a coarse d0 0.6 Hz off (the size
            # Survey measured on run5) and require the line-power peak to pull it back
            ref, e1 = _refine_d0(x, x.size // 2, ns, fc, fs, eps, d0 + 0.6)
            assert abs(ref - d0) < 0.05 and not e1 and row["d0_edge"] is False, (ref, d0, e1)
            # the EDGE: a coarse d0 2.0 Hz off peaks outside +-1.2 -> flagged, and the +-4 Hz retry recovers it
            r2, e2 = _refine_d0(x, x.size // 2, ns, fc, fs, eps, d0 + 2.0)
            r3, e3 = _refine_d0_checked(x, x.size // 2, ns, fc, fs, eps, d0 + 2.0)
            assert e2 and not e3 and abs(r3 - d0) < 0.05, (r2, e2, r3, e3, d0)
            out[(s_true, tau_true)] = err
            row2, s2 = tie_epoch(x, start, fs, ch, fc, eps, s_sign=-s_true)
            assert s2 == -s_true and row2.get("s_disagree") == 1 and row2["s_check"] == "disagree", row2
    x0 = x                                                               # eps ~ 0: the check must refuse, not decide
    r0, s0 = tie_epoch(x0, start, fs, ch, fc, 1e-9)
    assert "skip" in r0 and s0 is None, r0
    r1, _ = tie_epoch(x0, start, fs, ch, fc, 1e-9, s_sign=1); assert r1["s_check"] == "undecidable" and "s_disagree" not in r1, r1
    # ---- best_window: an 8-chunk epoch whose chunks 5-7 carry the comb 60 ns late (a disturbed stretch) ----
    def synth(nchunks, tau_of_chunk):
        L8 = nchunks * ch; i = np.arange(L8, dtype=np.float64); y = (rng.normal(size=L8) + 1j * rng.normal(size=L8)) * 0.3
        tk = np.array([tau_of_chunk(int(j // ch)) for j in range(0, L8, ch)]).repeat(ch)
        for n in ns:
            fb = _bb(n, fc, fs, eps, d0); cyc = (fb / fs) * (i - L8 // 2); cyc -= np.floor(cyc)
            y += 0.05 * np.exp(1j * (2 * np.pi * cyc + 2 * np.pi * (n - n0) * F0 * tk + 0.4))
        return y.astype(np.complex64)
    y8 = synth(8, lambda k: 5e-6 + (60e-9 if k >= 5 else 0.0))
    k0, score, tcs = best_window(lambda k: y8[k * ch:(k + 1) * ch], 8, fs, ch, fc, eps, 1)
    assert k0 in (0, 1) and max(score[:2]) < 1.0 and min(score[2:]) > 10.0, (k0, score)
    rowb, _ = tie_epoch(y8[k0 * ch:(k0 + 4) * ch], k0 * ch, fs, ch, fc, eps, 1)
    assert max(abs(v) for v in rowb["chunk_dev_ns"]) < 1.0, rowb["chunk_dev_ns"]
    short, _ = tie_epoch(np.zeros(3 * ch, np.complex64), 0, fs, ch, fc, eps); assert "skip" in short
    print("selftest OK -- tau error " + ", ".join(f"s={k[0]:+d} tau={k[1]*1e6:.3f}us: {v:+.3f} ns" for k, v in out.items())
          + f"; best_window avoids a 60 ns-late stretch (k0 {k0}, window max residuals {[round(v, 1) for v in score]} ns)"
          + f"; a coarse d0 0.6 Hz off is refined to {ref - d0:+.3f} Hz from truth; 2.0 Hz off flags the edge and the wide retry gives {r3 - d0:+.3f} Hz"
          + "; wrong s passed in is kept and flagged s_disagree; at eps ~ 0 orientation is refused (None) or 'undecidable' (fixed); a 3-chunk epoch is skipped")


if __name__ == "__main__":
    import sys
    if "--selftest" in sys.argv: _selftest()
    else: print(__doc__)
