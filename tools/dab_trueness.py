#!/usr/bin/env python3
"""dab_trueness.py FILE.c64|FILE.cs16 [--op FILE.json] [--fs HZ] [--fc HZ] [--adj-ppb X] | --selftest
A DAB (Mode I) block's CARRIER frequency and SYMBOL-CLOCK rate, each against the watermark comb in the SAME capture
(Caleb, 2026-12-09). File only, no hardware. Rates in ppb; no delays or arrival times are printed.

THE COMB AT VHF IS A LADDER, NOT A GRID. The i210's PEROUT edges truncate onto 8 ns ticks, so each comb harmonic is phase
modulated by a sawtooth at f_m = 32 kHz x frac(3906.25/(1+adj)) and carries sidebands mu x f_m. At 225 MHz (beta = F x 8 ns =
1.8) the strongest line is the SECOND-order sideband, and the true harmonic (mu = 0, exactly n x 32 kHz x (1 + eps_comb)) is
~18 dB down. Measured on BBG1 at 12B, 2026-12-09: f_m 10,728.2 Hz; and a DECOY 184.6 Hz from the true harmonic, the third
sideband of the neighbour (3 x 10,728.2 - 32,000), sits near zero offset in every other cell. So no line is taken as a
harmonic by being near the nominal grid. The whole ladder is fitted at once:
    F_apparent = (1 - rho_c) x (32 kHz x n + mu x f_m) - q,  with n odd for whole mu and n even for half mu
(the half orders are the period-2 edge modulation, on the even family), unknowns rho_c (receiver against comb), q (receiver
tuning) and f_m (measured, compared with the value predicted from the servo's adj). The order assignment is chosen as the one
that explains the most line power; a wrong choice of mu = 0 puts the strong lines on the wrong parity and explains little.
  (a) CARRIER: the block centre as received (guard correlation phase at lag Nu for the fraction of a carrier spacing, spectral
      position for whole carriers), minus the comb's mu = 0 grid at the block centre:
          carrier trueness = (centre - comb_at_F0) / F0                         [= eps_carrier - eps_comb]
  (b) SYMBOL CLOCK: the phase reference symbol (PRS) is IDENTICAL in every frame, so PRS(i) x conj(PRS(i-1)) cancels data and
      a static channel and leaves the frame-to-frame timing step as a phase slope across carriers; summed, fitted over the
      capture: the receiver's samples per DAB elementary period (rho_d).
          symbol-clock trueness = rho_c - rho_d                                 [= eps_dab_clock - eps_comb]
NARROW LINES ARE NOTCHED before any DAB estimate (Hann overlap-add, see notch_lines): the comb repeats every 75 samples at 2.4 MS/s,
which divides the 2400-sample useful symbol, so unnotched it correlates at the guard lag and pulls the carrier estimate
toward the receiver's own offset (found by this file's selftest before any field use, 2026-12-09).
eps_comb is the PHC's frequency against GPS over the capture, bounded separately from the servo's phase record."""
import sys, os, json, argparse
import numpy as np

EL = 2.048e6; TICK = 8e-9; FC32 = 32000.0

def notch_lines(x, db=10.0, seg=1 << 20, guard=2, block=512, band=None):
    """NOTCH THE NARROW LINES FIRST, by Hann-windowed overlap-add (50 % hop, the windows sum to one). NOT one full-length
    unwindowed FFT (dvbt_present.notch_lines): zeroing a line's core there leaves its sidelobes, i.e. the capture-edge
    discontinuity, as a residue comparable to the line itself in the first and last ~0.5 s, which biased this file's
    frame-timing slope by 4.4 ppb at 12 dB SNR in the selftest (2026-12-09). Per segment: bins more than `db` over the median
    of their `block`-bin neighbourhood, dilated by `guard` bins, are zeroed. Returns the cleaned signal and the fraction of
    bins removed. `band` (fraction of the sample rate), if given, also zeroes everything outside +-band: the adjacent DAB
    blocks sit 1.712 MHz away, inside a 2.4 MS/s window, and fill the null symbol (-5.9 dB null on 12B unfiltered)."""
    h = seg // 2; w = np.hanning(seg + 1)[:-1].astype(np.float32)
    outside = np.abs(np.fft.fftfreq(seg)) > band if band else None
    xp = np.concatenate([np.zeros(h, np.complex64), x, np.zeros(seg, np.complex64)]); out = np.zeros(len(xp), np.complex64)
    killed = 0; total = 0
    for s in range(0, len(xp) - seg + 1, h):
        X = np.fft.fft(xp[s:s + seg] * w); P = np.abs(X) ** 2
        nb = seg // block; med = np.repeat(np.median(P.reshape(nb, block), axis=1), block)
        kill = P > med * 10 ** (db / 10)
        if guard:
            k2 = kill.copy()
            for g in range(1, guard + 1): k2 |= np.roll(kill, g) | np.roll(kill, -g)
            kill = k2
        if outside is not None: kill &= ~outside; X[outside] = 0
        X[kill] = 0; killed += kill.sum(); total += seg
        out[s:s + seg] += np.fft.ifft(X).astype(np.complex64)
    return out[h:h + len(x)], killed / total

def params(fs):
    a = fs / EL
    return dict(a=a, Nu=int(round(2048 * a)), G=504 * a, P=2552 * a, NULL=2656 * a, FRAME=196608 * a)

def fm_from_adj(adj):
    return FC32 * ((31250e-9 / TICK / (1 + adj)) % 1.0)

# ---------------------------------------------------------------- comb ladder
def find_lines(x, fs, min_db=15.0, block=4096):
    n2 = 1 << int(np.floor(np.log2(len(x))))
    P = np.abs(np.fft.fft(x[:n2] * np.hanning(n2).astype(np.float32))) ** 2
    Xr = np.fft.fft(x[:n2]); df = fs / n2
    nb = n2 // block; med = np.median(P[:nb * block].reshape(nb, block), axis=1)
    ref = np.repeat(med, block); r = P[:nb * block] / ref
    h = max(1, int(25 / df)); cand = np.where(r > 10 ** (min_db / 10))[0]
    out = []
    for i in cand:
        lo, hi = max(0, i - h), min(len(r), i + h + 1)
        if r[i] < r[lo:hi].max(): continue
        out.append((i, 10 * np.log10(r[i])))
    return out, Xr, n2, df

def refine(Xr, n2, df, i, h=32):
    """Line frequency (Hz, signed baseband) from the band around bin i: inverse FFT to a K-sample series, then the peak of its
    Hann-windowed DTFT within +-1.5 bins (no unwrapping, so weak lines do not slip)."""
    idx = (i + np.arange(-h, h + 1)) % n2; K = 2 * h + 1
    yd = np.fft.ifft(np.roll(Xr[idx], -h)) * np.hanning(K)
    d = np.linspace(-1.5, 1.5, 601); E = np.exp(-2j * np.pi * np.outer(d, np.arange(K)) / K)
    S = np.abs(E @ yd) ** 2; j = int(np.argmax(S))
    if 0 < j < len(d) - 1:
        a, b, c = np.log(S[j - 1:j + 2] + 1e-300)
        dj = 0.5 * (a - c) / (a - 2 * b + c) if (a - 2 * b + c) != 0 else 0.0
    else: dj = 0.0
    fb = (i if i < n2 // 2 else i - n2) * df
    return fb + (d[j] + dj * (d[1] - d[0])) * df

def comb_ladder(x, fs, fc, f0, fm_pred, min_db=15.0, tol=40.0, mu_range=(-4, 7)):
    L, Xr, n2, df = find_lines(x, fs, min_db=min_db)
    edge = 0.46 * fs
    rows = []
    for i, snr in L:
        fb = (i if i < n2 // 2 else i - n2) * df
        if abs(fb) > edge: continue
        rows.append((fc + fb, snr, i))
    if len(rows) < 6: return None
    F = np.array([r[0] for r in rows]); S = np.array([r[1] for r in rows])
    mus = np.arange(2 * mu_range[0], 2 * mu_range[1] + 1) / 2.0
    def assign(q0):
        out = []
        for k in range(len(F)):
            best = None
            for mu in mus:
                v = F[k] - q0 - mu * fm_pred; n = int(np.round(v / FC32)); res = v - n * FC32
                if (n + int(2 * mu)) % 2 == 1 and abs(res) < tol and (best is None or abs(res) < abs(best[2])): best = (n, mu, res)
            if best: out.append((k,) + best)
        return out
    # candidate harmonics: line offsets within 1.5 kHz of a cell nominal, clustered
    off = F - np.round(F / FC32) * FC32; cands = []
    for o in sorted(off[np.abs(off) < 1500]):
        if not cands or abs(o - cands[-1][-1]) > 3: cands.append([o])
        else: cands[-1].append(o)
    cands = [float(np.median(c)) for c in cands]
    # Explained line power alone CANNOT pick mu = 0: the ladder is periodic in mu, and wherever k x f_m lands near a whole number
    # of 64 kHz (6 x 10,728.2 = 64,000 + 369 on 12B) the candidate q0 + k f_m - 64 kHz x (k f_m // 64 kHz) relabels every line k
    # orders down with the parity preserved (12B, 2026-12-09: 0.84 of the true score). The AMPLITUDE pattern decides: the
    # 8 ns sawtooth puts the power near order +-beta (beta = F x 8 ns), so each candidate's integer-order powers are correlated
    # with sinc^2(+-beta - mu), and among candidates explaining at least half the best power the best-correlated one wins.
    beta = f0 * TICK; mint = np.arange(int(np.floor(mus.min())), int(np.ceil(mus.max())) + 1)
    def pattern(A):
        p = np.zeros(len(mint))
        for a in A:
            if float(a[2]).is_integer(): p[int(a[2]) - mint[0]] += 10 ** (S[a[0]] / 10)
        best = 0.0
        for sgn in (1, -1):
            e = np.sinc(sgn * beta - mint) ** 2
            best = max(best, float(np.dot(p, e) / (np.linalg.norm(p) * np.linalg.norm(e) + 1e-300)))
        return best
    scored = []
    for q0 in cands:
        A = assign(q0)
        if A: scored.append((float(sum(10 ** (S[a[0]] / 10) for a in A)), q0, A, pattern(A)))
    if not scored: return None
    wmax = max(s[0] for s in scored)
    pool = sorted([s for s in scored if s[0] >= 0.5 * wmax], key=lambda s: -s[3])
    w0, q0, A, corr = pool[0]
    # runner-up among candidates far enough away to assign DIFFERENT orders (one within the tolerance re-assigns the same lines,
    # which is not an ambiguity: seen on 12B as a runner-up of exactly 1.000)
    far = [s for s in pool[1:] if abs(s[1] - q0) > 2 * tol]
    runner = far[0][3] / corr if far else 0.0
    # refine assigned lines and fit F_app - 32k n = -rho (32k n - f0) + b0 + mu fm'
    Fr = np.array([fc + refine(Xr, n2, df, rows[a[0]][2]) for a in A]); n = np.array([a[1] for a in A], float)
    mu = np.array([a[2] for a in A]); wts = 10 ** (S[[a[0] for a in A]] / 10)
    keep = np.ones(len(Fr), bool)
    for _ in range(4):
        X = np.c_[FC32 * n[keep] - f0, np.ones(keep.sum()), mu[keep]]; y = Fr[keep] - FC32 * n[keep]; W = wts[keep]
        cf, *_ = np.linalg.lstsq(X * np.sqrt(W)[:, None], y * np.sqrt(W), rcond=None)
        resid_all = (Fr - FC32 * n) - np.c_[FC32 * n - f0, np.ones(len(n)), mu] @ cf
        sres = 1.4826 * np.median(np.abs(resid_all[keep] * np.sqrt(wts[keep] / np.median(wts[keep]))))
        new = np.abs(resid_all * np.sqrt(wts / np.median(wts[keep]))) < 5 * max(sres, 1e-6)
        if (new == keep).all(): break
        keep = new
    X = np.c_[FC32 * n[keep] - f0, np.ones(keep.sum()), mu[keep]]; y = Fr[keep] - FC32 * n[keep]; W = wts[keep]
    Xw = X * np.sqrt(W)[:, None]; cf, *_ = np.linalg.lstsq(Xw, y * np.sqrt(W), rcond=None)
    r = y - X @ cf; dof = max(keep.sum() - 3, 1); s2 = float(np.sum(W * r ** 2) / dof)
    cov = np.linalg.inv(Xw.T @ Xw) * s2
    dom = mu[np.argmax(wts)]
    m0 = (mu == 0) & keep
    # cross-check: the true harmonics ALONE (mu = 0: no f_m term, unsmeared by the servo's adj changes), straight line at F0
    at_h = None
    if m0.sum() >= 2:
        xh = FC32 * n[m0] - f0; yh = Fr[m0] - FC32 * n[m0]
        at_h = float(np.polyfit(xh, yh, 1)[1]) if np.ptp(xh) > 0 else float(np.mean(yh))
    return dict(lines=int(keep.sum()), rejected=int((~keep).sum()), harmonic_lines=int(m0.sum()), mu_used=sorted(set(mu[keep].tolist())),
                at_f0_harmonics_only=at_h,
                rho_c=-cf[0], rho_c_se=float(np.sqrt(cov[0, 0])), at_f0=float(cf[1]), at_f0_se=float(np.sqrt(cov[1, 1])),
                fm_meas=float(cf[2]), fm_se=float(np.sqrt(cov[2, 2])), fm_pred=float(fm_pred), dominant_mu=float(dom),
                beta=float(f0 * TICK), pattern_corr=float(corr), runner_up=float(runner), resid_hz=float(np.sqrt(np.average(r ** 2, weights=W))),
                table=dict(n=n[keep], mu=mu[keep], F=Fr[keep], snr=10 * np.log10(wts[keep])))

# ---------------------------------------------------------------- DAB
def dab(y, fs):
    """Frame grid, coarse carrier, and per-frame PRS phase and timing (cumulative, from consecutive PRS products)."""
    p = params(fs); Nu, G, Ps, NULL, FR = p["Nu"], p["G"], p["P"], p["NULL"], p["FRAME"]
    e = np.abs(y).astype(np.float64) ** 2; c = np.concatenate([[0], np.cumsum(e)]); Ln = int(NULL)
    ma = (c[Ln:] - c[:-Ln]) / Ln
    # the null's phase from ALL frames at once (power folded at the frame period), never from the first frame alone: one junk
    # stretch at the start threw the whole grid off on 12A and 12C (8 frames kept, a -15 % symbol clock; 2026-12-10)
    FRi = int(round(FR)); nf = len(ma) // FRi
    if nf < 6: raise SystemExit("capture too short: need at least 6 DAB frames (0.6 s)")
    fold = ma[:nf * FRi].reshape(nf, FRi).mean(axis=0); s0 = int(np.argmin(fold))
    fi, st = [], []
    for i in range(-1, nf + 2):
        cc = s0 + i * FR; lo = int(cc - G / 2); hi = int(cc + G / 2)
        if lo < 0 or hi > len(ma): continue
        fi.append(i); st.append(lo + int(np.argmin(ma[lo:hi])))
    fi = np.array(fi, float); st = np.array(st, float)
    null_db = 10 * np.log10(np.median(ma[st.astype(int)]) / np.median(ma))
    if null_db > -3.0: raise SystemExit("NO DAB null symbol found (null %.1f dB against the median): not a DAB block, or too weak" % null_db)
    r = st - fi * FR; good = np.abs(r - np.median(r)) < G / 4
    cfr = np.polyfit(fi[good], st[good], 1); rho0 = cfr[0] / FR - 1; s_fit = np.polyval(cfr, fi)
    k = np.fft.fftfreq(Nu, 1.0 / Nu); act = (np.abs(k) >= 1) & (np.abs(k) <= 768); kk = k[act]
    sc = 1 + rho0; Gi = int(G)
    # coarse carrier: guard correlation (fraction of a carrier spacing) and spectral position (whole carriers)
    per = []; Pavg = np.zeros(Nu)
    for i, s in enumerate(s_fit):
        if not good[i] or s < 0 or s + FR > len(y): continue
        m = 0j
        for j in range(76):
            gi = int(s + NULL * sc + j * Ps * sc)
            m += np.sum(y[gi:gi + Gi] * np.conj(y[gi + Nu:gi + Nu + Gi]))
            if j % 8 == 1: Pavg += np.abs(np.fft.fft(y[gi + Gi // 2:gi + Gi // 2 + Nu])) ** 2
        per.append(m)
    per = np.array(per)
    frac_hz = -np.angle(per.sum()) * fs / (2 * np.pi * Nu)
    shifts = np.arange(-30, 31); ki = np.round(k).astype(int)
    score = [Pavg[(ki >= -768 + s) & (ki <= 768 + s)].sum() for s in shifts]
    whole = np.round((shifts[int(np.argmax(score))] * 1000.0 - frac_hz) / 1000.0)
    cfo = whole * 1000.0 + frac_hz
    # PRS of successive kept frames (identical content: data and a static channel cancel; gaps are fine)
    t = np.arange(len(y)) / fs
    yr = y * np.exp(-2j * np.pi * cfo * t).astype(np.complex64)
    backoff = G / 4; X = []; fidx = []; wc = []
    for i, s in enumerate(s_fit):
        w0 = s + NULL * sc + (G - backoff) * sc; W = int(np.floor(w0)); fr = w0 - W
        if not good[i] or W < 0 or W + Nu >= len(yr): continue
        X.append(np.fft.fft(yr[W:W + Nu])[act] * np.exp(2j * np.pi * kk * fr / Nu)); fidx.append(fi[i]); wc.append(w0 + Nu / 2)
    X = np.array(X); fidx = np.array(fidx); wc = np.array(wc)
    tau = [0.0]; theta = [0.0]
    for a in range(1, len(X)):
        D = X[a] * np.conj(X[a - 1]); c0 = np.angle(np.sum(D)); w = np.abs(D); ph = np.angle(D * np.exp(-1j * c0))
        km = np.sum(w * kk) / w.sum(); pm = np.sum(w * ph) / w.sum()
        b = np.sum(w * (kk - km) * (ph - pm)) / np.sum(w * (kk - km) ** 2)
        tau.append(tau[-1] - b * Nu / (2 * np.pi)); theta.append(theta[-1] + c0 + pm - b * km)
    tau = np.array(tau); theta = np.array(theta)
    # full-capture (uniform-weight) estimates, kept as a cross-check
    cfit, cov = np.polyfit(fidx, tau, 1, cov=True); rho_d = rho0 + cfit[0] / FR
    pf, pcov = np.polyfit(wc / fs, theta, 1, cov=True)
    return dict(frames=int(len(X)), null_db=float(null_db), FR=FR, rho0=float(rho0), cfo_coarse_hz=float(cfo),
                cfo_hz=float(cfo + pf[0] / (2 * np.pi)), cfo_se_hz=float(np.sqrt(pcov[0, 0]) / (2 * np.pi)),
                rho_d=float(rho_d), rho_d_se=float(np.sqrt(cov[0, 0]) / FR), fidx=fidx, win_centre=wc, tau=tau, theta=theta)

def same_time(x, fs, fc, f0, d, c, min_db=25.0, max_lines=80):
    """THE RESULT. Comb and DAB measured on the SAME time grid, frame by frame, and differenced there, so the receiver's LO and
    sample-clock wander cancels (the watermark's own principle). For each kept frame, a Hann block one frame long centred on the
    PRS window demodulates every strong comb line at its ladder-model frequency; each line's phase is referenced to the DAB's
    phase in that frame and unwrapped; per frame a weighted fit across lines, phase = A + B x (F - F0) + C x mu, gives
    A = comb at the block centre minus the DAB carrier (phase), B = comb timing against the receiver's sample clock, C = the f_m
    (servo adj) wander. Then
      carrier trueness: slope of A over time -> DAB carrier minus comb at F0
      clock trueness:   slope of (comb timing - DAB timing) over time, plus the two models' rates (rho_c fit - rho0)
    The full-capture estimates weight time differently (Hann over the capture for comb lines, uniform for the DAB), so any
    NONLINEAR receiver wander inside a capture biases their difference; measured on BBG1 2026-12-10: its rate against the DAB
    moved 457 -> 506 ppb in 40 s."""
    T = c["table"]; o = np.argsort(-T["snr"]); sel = o[T["snr"][o] >= min_db][:max_lines]
    if len(sel) < 6 or len(set(T["mu"][sel])) < 2: return None
    n = T["n"][sel]; mu = T["mu"][sel]; wl = 10 ** (T["snr"][sel] / 10)
    rho, b0, fmp = c["rho_c"], c["at_f0"], c["fm_meas"]
    fb = FC32 * n - rho * (FC32 * n - f0) + b0 + mu * fmp - fc          # baseband, from the ladder model (RF minus tune)
    Ff = FC32 * n + mu * fmp - f0
    B = int(round(d["FR"])); jj = np.arange(B)
    E0 = (np.hanning(B)[None, :] * np.exp(-2j * np.pi * np.outer(fb, jj) / fs)).astype(np.complex64)
    Z = []; ok = []
    for a, cpos in enumerate(d["win_centre"]):
        s0 = int(round(cpos - B / 2))
        if s0 < 0 or s0 + B > len(x): ok.append(False); Z.append(np.zeros(len(fb), complex)); continue
        z = (E0 @ x[s0:s0 + B]) * np.exp(-2j * np.pi * fb * s0 / fs) * np.exp(-1j * d["theta"][a])
        Z.append(z); ok.append(True)
    Z = np.array(Z); ok = np.array(ok)
    if ok.sum() < 6: return None
    Z = Z[ok]; tt = d["win_centre"][ok] / fs; tt = tt - tt[0]; taud = d["tau"][ok] / fs
    ph = np.unwrap(np.angle(Z), axis=0); ph = ph - ph[0]
    use = np.ones(len(sel), bool); dropped = 0
    for _ in range(3):
        Xd = np.c_[np.ones(use.sum()), Ff[use], mu[use]]; Wd = np.sqrt(wl[use])
        coef = np.array([np.linalg.lstsq(Xd * Wd[:, None], ph[a, use] * Wd, rcond=None)[0] for a in range(len(ph))])
        rall = ph - coef @ np.c_[np.ones(len(sel)), Ff, mu].T
        rl = np.sqrt(np.mean(rall ** 2, axis=0)); lim = max(3 * np.median(rl[use]), 0.3)
        new = rl < lim
        if (new == use).all() or new.sum() < 6 or len(set(mu[new])) < 2: break
        use = new
    dropped = int((~use).sum()); resid = rall[:, use]; wl = wl[use]
    A_, B_ = coef[:, 0], coef[:, 1]
    pa, ca = np.polyfit(tt, A_, 1, cov=True)
    car_hz = d["cfo_coarse_hz"] - b0 - pa[0] / (2 * np.pi)
    tc = -B_ / (2 * np.pi)
    pb, cb = np.polyfit(tt, tc - taud, 1, cov=True)
    clk = (rho - d["rho0"]) + pb[0]
    # cross-check: the clock from the dominant order ALONE (one mu, so no f_m term to estimate: if the servo's f_m wander leaks
    # into the timing through the mu regressor, this disagrees)
    clk_dom = None; mdom = mu[use][np.argmax(wl)]; sd = use & (mu == mdom)
    if sd.sum() >= 6:
        X1 = np.c_[np.ones(sd.sum()), Ff[sd]]; W1 = np.sqrt(10 ** (T["snr"][sel][sd] / 10))
        B1 = np.array([np.linalg.lstsq(X1 * W1[:, None], ph[a, sd] * W1, rcond=None)[0][1] for a in range(len(ph))])
        clk_dom = float(((rho - d["rho0"]) + np.polyfit(tt, -B1 / (2 * np.pi) - taud, 1)[0]) * 1e9)
    return dict(lines=int(use.sum()), dropped=dropped, frames=int(ok.sum()), carrier_hz=float(car_hz), carrier_ppb=float(car_hz / f0 * 1e9),
                carrier_se_ppb=float(np.sqrt(ca[0, 0]) / (2 * np.pi) / f0 * 1e9), clock_ppb=float(clk * 1e9),
                clock_se_ppb=float(np.sqrt(cb[0, 0]) * 1e9), clock_dominant_order_ppb=clk_dom, line_phase_rms_rad=float(np.sqrt(np.average(resid ** 2, axis=1, weights=wl).mean())),
                A_curvature_rad=float(np.std(A_ - np.polyval(pa, tt))), timing_resid_ns=float(np.std(tc - taud - np.polyval(pb, tt)) * 1e9))

def analyse(x, fs, fc, f0, fm_pred):
    y, frac = notch_lines(x, band=790e3 / fs)
    d = dab(y, fs); d["notched_pct"] = 100 * frac
    # two passes: the servo moves f_m by ~1.25 Hz per ppb of adj during a capture, so the predicted f_m can be several Hz off
    # and high orders mis-assign inside a 40 Hz tolerance (11A, 00:52Z 12-10: f_m 3.5 Hz off, ladder residual 5 Hz). The second
    # pass re-assigns with the MEASURED f_m and an 8 Hz tolerance.
    c = comb_ladder(x, fs, fc, f0, fm_pred)
    if c: c = comb_ladder(x, fs, fc, f0, c["fm_meas"], tol=8.0) or c
    d["comb"] = c
    # QUALITY GATES: a capture that fails one gives no trueness (it printed -48.9 / +148 ppb before these existed)
    qc = []
    if not c: qc.append("no comb ladder")
    else:
        if c["harmonic_lines"] < 2: qc.append("fewer than 2 harmonics")
        if c["resid_hz"] > 0.3: qc.append("ladder residual %.2f Hz > 0.3" % c["resid_hz"])
        if c["pattern_corr"] < 0.9: qc.append("order powers match the 8 ns sawtooth at only %.2f < 0.9" % c["pattern_corr"])
        if c["rho_c_se"] * 1e9 > 30: qc.append("comb scale +-%.0f ppb > 30" % (c["rho_c_se"] * 1e9))
        if c["at_f0_harmonics_only"] is not None and abs(c["at_f0"] - c["at_f0_harmonics_only"]) > 1.0:
            qc.append("ladder and harmonics-alone disagree by %.2f Hz > 1" % abs(c["at_f0"] - c["at_f0_harmonics_only"]))
    d["qc_fail"] = qc
    if c and not qc:
        d["full_carrier_ppb"] = (d["cfo_hz"] - c["at_f0"]) / f0 * 1e9
        d["full_clock_ppb"] = (c["rho_c"] - d["rho_d"]) * 1e9
        s = same_time(x, fs, fc, f0, d, c)
        if s and s["line_phase_rms_rad"] > 0.3: qc.append("line phase residual %.2f rad > 0.3" % s["line_phase_rms_rad"]); s = None
        if s:
            d["same_time"] = s
            d["carrier_ppb"], d["carrier_se_ppb"], d["clock_ppb"], d["clock_se_ppb"] = s["carrier_ppb"], s["carrier_se_ppb"], s["clock_ppb"], s["clock_se_ppb"]
    return d

def show(tag, o):
    print("%s: %d frames, null %.1f dB, %.2f %% of bins notched; centre %+.3f Hz from the tune (coarse %+.3f); rho_d %+.2f ppb" % (
        tag, o["frames"], o["null_db"], o["notched_pct"], o["cfo_hz"], o["cfo_coarse_hz"], o["rho_d"] * 1e9))
    c = o.get("comb")
    if not c: print("   comb: ladder not found: no trueness"); return
    print("   comb ladder: %d lines (%d rejected), %d harmonics (mu=0); orders %s; dominant mu %+.1f (beta %.2f); f_m %.2f Hz "
          "(predicted %.2f); pattern corr %.3f, runner-up at %.3f of it; resid %.3f Hz" % (c["lines"], c["rejected"], c["harmonic_lines"], c["mu_used"], c["dominant_mu"],
          c["beta"], c["fm_meas"], c["fm_pred"], c["pattern_corr"], c["runner_up"], c["resid_hz"]))
    print("   rho_c %+.2f +- %.2f ppb; comb grid at the block centre %+.3f Hz (harmonics alone: %s)" % (c["rho_c"] * 1e9, c["rho_c_se"] * 1e9,
          c["at_f0"], "%+.3f Hz" % c["at_f0_harmonics_only"] if c["at_f0_harmonics_only"] is not None else "n/a"))
    if "full_carrier_ppb" in o:
        print("   full-capture cross-check: carrier %+.2f ppb, clock %+.2f ppb" % (o["full_carrier_ppb"], o["full_clock_ppb"]))
    if o.get("qc_fail"): print("   QC FAIL: " + "; ".join(o["qc_fail"]) + " -> no trueness")
    s = o.get("same_time")
    if s:
        print("   same-time: %d lines (%d dropped) x %d frames; line phase rms %.3f rad; carrier phase curvature %.3f rad; timing resid %.2f ns" % (
            s["lines"], s["dropped"], s["frames"], s["line_phase_rms_rad"], s["A_curvature_rad"], s["timing_resid_ns"]))
        print("   CARRIER trueness %+.2f +- %.2f ppb; SYMBOL-CLOCK trueness %+.2f +- %.2f ppb (both against the comb, same-time)%s" % (
            o["carrier_ppb"], o["carrier_se_ppb"], o["clock_ppb"], o["clock_se_ppb"],
            "; clock from the dominant order alone %+.2f" % s["clock_dominant_order_ppb"] if s["clock_dominant_order_ppb"] is not None else ""))
    elif not o.get("qc_fail"): print("   same-time: too few strong comb lines or orders: no trueness")

# ---------------------------------------------------------------- constructed data
def synth(rng, fs, seconds, f0, eps_car, eps_clk, eps_x, q, fm, snr_db, multipath=False, with_dab=True, comb_db=45.0, wander=False):
    """DAB Mode I (identical PRS each frame, pi/4-DQPSK) at clock (1+eps_clk) and RF F0(1+eps_car), received by a receiver whose
    sample clock and LO run at (1+eps_x) with LO error q (Hz); plus the comb ladder (comb clock = truth) with the PM sawtooth
    amplitudes |sinc(beta - mu)| on odd n, half orders at 0.2x on even n, and a weak even family; Gaussian noise. DAB in-band
    density is snr_db over the noise; the strongest comb line about comb_db over the noise in a 0.5 Hz bin."""
    from scipy.signal import resample
    p = params(fs); nfr = int(np.ceil(seconds / 0.096)) + 3
    kc = np.r_[np.arange(-768, 0), np.arange(1, 769)]; prs = np.exp(1j * np.pi / 2 * rng.integers(0, 4, len(kc)))
    N0 = 1.0; dab_pw = N0 * fs * 10 ** (snr_db / 10) * (1.536e6 / fs)
    n_out = int(round(nfr * 196608 * p["a"] * (1 + eps_x) / (1 + eps_clk)))
    if with_dab:
        sig = []
        for _ in range(nfr):
            sig.append(np.zeros(2656, complex)); z = prs.copy()
            for j in range(76):
                if j: z = z * np.exp(1j * np.pi / 4 * (2 * rng.integers(0, 4, len(kc)) + 1))
                F = np.zeros(2048, complex); F[kc % 2048] = z; u = np.fft.ifft(F) * np.sqrt(2048)
                sig.append(np.concatenate([u[-504:], u]))
        s = np.concatenate(sig)
        if multipath: s = s + 0.45 * np.exp(1j) * np.roll(s, 6) + 0.2 * np.exp(2.1j) * np.roll(s, 19)
        yv = resample(s, n_out); ratio = n_out / len(s)
        yv = yv / np.sqrt(np.mean(np.abs(yv) ** 2)) * np.sqrt(dab_pw)
    else:
        yv = np.zeros(n_out, complex); ratio = n_out / (nfr * 196608)
    t = np.arange(n_out) / fs
    cfo = f0 * (1 + eps_car) * (1 - eps_x) - f0 - q
    yv = (yv * np.exp(2j * np.pi * cfo * t)).astype(np.complex64)
    A = np.sqrt(N0 * 0.5 * 10 ** (comb_db / 10)); beta = f0 * TICK
    fam = [(1, float(m), 1.0) for m in range(-3, 8)] + [(0, m + 0.5, 0.2) for m in range(0, 4)] + [(0, 1.0, 0.05), (0, 2.0, 0.05)]
    z = np.exp(2j * np.pi * 2 * FC32 * (1 - eps_x) * t).astype(np.complex64)
    # wander (wander=True): the receiver's LO frequency moves 1.5 Hz peak in a 5 s sine plus a 0.4 Hz/s ramp (common to
    # every component), and the servo moves f_m 0.6 Hz peak in a 3.7 s sine (scaled by mu): NONLINEAR within the capture
    if wander:
        Plo = 2 * np.pi * (-1.5 * 5 / (2 * np.pi) * np.cos(2 * np.pi * t / 5 + 0.7) + 0.2 * t ** 2)
        Pm = 2 * np.pi * (-0.6 * 3.7 / (2 * np.pi) * np.cos(2 * np.pi * t / 3.7 + 2.0))
        yv = yv * np.exp(1j * Plo).astype(np.complex64)
    else: Plo = Pm = None
    for par, mu, g in fam:
        amp = A * g * abs(np.sinc(beta - mu))
        if amp < A * 1e-3: continue
        nlo = int((f0 - 0.47 * fs) // FC32); nlo += (nlo % 2 != par); nhi = int((f0 + 0.47 * fs) // FC32)
        ns = np.arange(nlo, nhi + 1, 2); cj = (amp * np.exp(1j * rng.uniform(0, 2 * np.pi, len(ns)))).astype(np.complex64)
        acc = np.full(n_out, cj[-1], np.complex64)
        for c_ in cj[-2::-1]: acc = acc * z + c_
        base = (FC32 * ns[0] + mu * fm) * (1 - eps_x) - f0 - q
        ph = 2 * np.pi * base * t
        if Plo is not None: ph = ph + Plo + mu * Pm
        yv += acc * np.exp(1j * ph).astype(np.complex64)
    yv += (np.sqrt(N0 * fs / 2) * (rng.standard_normal(n_out) + 1j * rng.standard_normal(n_out))).astype(np.complex64)
    cut = int(0.03 * fs); yv = yv[cut:cut + int(seconds * fs)]
    rho_d_true = ratio / p["a"] - 1
    return yv / np.float32(np.sqrt(np.mean(np.abs(yv) ** 2)) * 8), rho_d_true

def selftest():
    rng = np.random.default_rng(12); fs = 2.4e6; f0 = 225.648e6; ok = True
    cases = [("locked +37 ppb, receiver +350 ppb / -183 Hz, f_m 10727 (the decoy present), SNR 20 dB, LO and f_m WANDER", +37e-9, +37e-9, +350e-9, -183.0, 10727.0, 20.0, False, True),
             ("locked -210 ppb, receiver -1.2 ppm / +95 Hz, f_m 5273, SNR 12 dB, 3-path channel", -210e-9, -210e-9, -1200e-9, +95.0, 5273.0, 12.0, True, False),
             ("UNLOCKED: carrier 0, clock +500 ppb, receiver +80 ppb / +260 Hz, f_m 8130, SNR 18 dB, WANDER", 0.0, +500e-9, +80e-9, +260.0, 8130.0, 18.0, False, True)]
    for name, ec, ek, ex, q, fm, snr, mp, wd in cases:
        x, rho_d_true = synth(rng, fs, 2.5, f0, ec, ek, ex, q, fm, snr, multipath=mp, wander=wd)
        clk_true = ((1 + ex) / (1 + rho_d_true) - 1) * 1e9
        o = analyse(x, fs, f0, f0, fm + 1.3)
        print("  constructed: " + name); show("   ", o)
        c = o.get("comb") or {}
        g1 = "carrier_ppb" in o and abs(o["carrier_ppb"] - ec * 1e9) <= max(3 * o["carrier_se_ppb"], 0.3)
        g2 = "clock_ppb" in o and abs(o["clock_ppb"] - clk_true) <= max(3 * o["clock_se_ppb"], 1.0)
        g3 = abs(c.get("fm_meas", 0) - fm) < 2.0
        print("    truth: carrier %+.2f ppb, clock %+.2f ppb (as built), f_m %.1f Hz -> carrier %s, clock %s, ladder %s" % (
            ec * 1e9, clk_true, fm, "ok" if g1 else "WRONG", "ok" if g2 else "WRONG", "ok" if g3 else "WRONG"))
        ok = ok and g1 and g2 and g3
    x, _ = synth(rng, fs, 1.5, f0, 0, 0, +350e-9, -183.0, 10727.0, 20.0, with_dab=False)
    try:
        analyse(x, fs, f0, f0, 10728.3); print("  comb and noise, no DAB: analysed -> WRONG (must refuse)"); ok = False
    except SystemExit as e:
        print("  comb and noise, no DAB: refused (%s) -> ok" % e)
    print("selftest", "PASS" if ok else "FAIL"); return ok

if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file"); ap.add_argument("--op"); ap.add_argument("--fs", type=float); ap.add_argument("--fc", type=float)
    ap.add_argument("--adj-ppb", type=float); ap.add_argument("--json-out")
    A = ap.parse_args(); op = json.load(open(A.op)) if A.op else {}
    fs = A.fs or op.get("rate"); fc = A.fc or op.get("fc")
    adj = A.adj_ppb
    if adj is None and op.get("servo_before"):
        adj = float(op["servo_before"].split("freq")[1].split()[0])
    if fs is None or fc is None or adj is None: sys.exit("need --fs, --fc and --adj-ppb (or --op with rate, fc and the servo line)")
    if A.file.endswith(".cs16"):
        r = np.fromfile(A.file, dtype=np.int16).astype(np.float32) / 16384; x = (r[0::2] + 1j * r[1::2]).astype(np.complex64); del r
    else: x = np.fromfile(A.file, dtype=np.complex64)
    o = analyse(x, fs, fc, fc, fm_from_adj(adj * 1e-9))
    show("%s %s" % (op.get("block", A.file), op.get("t_start", "")), o)
    if A.json_out:
        o2 = {k: v for k, v in o.items() if not isinstance(v, np.ndarray)}
        if o2.get("comb"): o2["comb"] = {k: v for k, v in o2["comb"].items() if k != "table"}
        o2.update(block=op.get("block"), t_start=op.get("t_start"), adj_ppb=adj, fc=fc, fs=fs)
        json.dump(o2, open(A.json_out, "w"), default=float)
