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
    B = 2; p = np.abs(x) ** 2; nb = p.size // B; env = p[:nb * B].reshape(nb, B).mean(1)
    NB = int(fs) // B; k = nb // NB * NB; rise_s = None
    if k >= NB:
        prof = env[:k].reshape(-1, NB).mean(0); sm = np.convolve(np.r_[prof, prof[:200]], np.ones(200) / 200, 'valid')[:NB]
        hi = sm > np.median(sm); edges = np.where(np.diff(hi.astype(int)) != 0)[0]
        rise = [int(e) for e in edges if not hi[e] and hi[(e + 1) % NB]]
        rise_s = int(start + (rise[0] * B + 100 * B)) if rise else -1
    row = dict(n0=int(start), nch=int(nch), iref=int(start + iref), tau_ns=float(tau * 1e9), rms_rad=rms,
               chunk_dev_ns=[round(float(v) * 1e9, 3) for v in dc], tau_ext_ns=float(tau_ext * 1e9), eps_tie_ppm=float(-adv * 1e6),
               eps_used_ppm=float(eps * 1e6), d0_hz=d0, d0_raw_hz=d0_raw, d0_ref_hz=d0, d0_edge=bool(d0_edge), d0_sd=d0_sd, snr_med_db=float(np.median(snr)), nlines=int((snr > 10).sum()),
               sdp0_rise_sample=rise_s, s=int(s_sign), s_first=bool(first),
               adv_ns={str(q): round(v * 1e9, 3) for q, v in adv_by.items()}, adv_pred_ns=round(pred * 1e9, 3))
    row["s_check"] = ("agree" if s_pref == s_sign else "disagree") if decidable else "undecidable"
    if decidable and s_pref != s_sign: row["s_disagree"] = 1
    return row, s_sign


def _selftest():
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
                # PHC time of sample (start+j) is tau_true + (j - iref)*(1+eps)/fs past a comb epoch; line phase at iref is
                # s*2*pi*fn*tau plus a common term, rotating at the line's baseband frequency
                ph0 = s_true * 2 * np.pi * fn * tau_true + 0.4
                cyc = (fb / fs) * (i - L // 2); cyc -= np.floor(cyc)
                x += 0.05 * np.exp(1j * (2 * np.pi * cyc + ph0))
            x *= np.where(((i + 500000) % fs) < fs / 2, 1.0, 1.05)                 # SDP0 envelope step, 1 Hz
            x = x.astype(np.complex64)
            row, s = tie_epoch(x, start, fs, ch, fc, eps)
            err = (row["tau_ns"] - tau_true * 1e9 + P * 5e8) % (P * 1e9) - P * 5e8
            assert s == s_true, (s, s_true, row["adv_ns"], row["adv_pred_ns"])
            assert abs(err) < 0.5, (tau_true, row["tau_ns"], err)
            assert abs(row["eps_tie_ppm"] - eps * 1e6) < 0.02, row["eps_tie_ppm"]
            assert max(abs(v) for v in row["chunk_dev_ns"]) < 1.0, row["chunk_dev_ns"]
            assert row["nlines"] == len(ns) and row["sdp0_rise_sample"] not in (None, -1), row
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
