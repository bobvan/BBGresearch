#!/usr/bin/env python3
"""HD Radio time-domain frame fold, X310 CONTROL (Survey, 2026-12-18). MadHat data only: no blind data.

The reference subcarriers carry a per-frame-periodic DBPSK pattern, so frame k+1 = (+-1) x frame k for them, while the
payload, the FM host and the noise do not repeat. At 744,187.5 S/s, Tf = 1,105,920 samples exactly. Folding N frames at
Tf with a carrier step nu (searched over [0,1), which also absorbs the per-frame sign) keeps the reference subcarriers
and averages the rest down by N. The folded frame is tiled (each tile given the true carrier step and rate shift so the
stream is continuous) and timed by the patched nrsc5. The fold's block timing is compared with the CLEAN, unfolded decode
of the same raw (truth), modulo one L1 block.

usage: hd_fold2.py RAW.sc16 RATE FC STATION_MHZ X310_HD_DB TARGET_HD_DB FLOOR_DBHZ --n 1,2,4 [--seed S] [--eps-ppm E]
       [--search-ppm W] [--inject-ppm I]
  --inject-ppm I : time-stretch the channelized stream by I ppm (test of the rate search; carrier is offset to match,
                   as one receiver crystal would do)
  --search-ppm W : search the residual rate over +-W ppm (step set by the coherence need); 0 = no search
"""
import json, os, subprocess, sys, tempfile
from fractions import Fraction as Fr
import numpy as np
from scipy.signal import resample_poly

NRSC5 = '/home/bob/src/nrsc5/build/src/nrsc5'
MASK = False
TRACK = False
LAST_MASK = {}
LAST_TRACK = {}
FS = 744187.5
TF = 1105920                       # samples per L1 frame at FS (65536/44100 s)
BLK = TF // 16                     # 69,120
DSC = FS / 2048                    # subcarrier spacing, 363.37 Hz
REFS = [s * (546 - 19 * j) for s in (1, -1) for j in range(11)]     # primary main reference subcarriers (MP1, all modes)


def noise_var_counts(x310_db, target_db, floor_dbhz, R):
    S = 10 ** (x310_db / 10) - 1
    if target_db >= x310_db: return 0.0
    return (S / (10 ** (target_db / 10) - 1) - 1) * 10 ** (floor_dbhz / 10) * R * 32768.0 ** 2


def channelize(raw, R, fc, st_hz, v, rng):
    mm = np.memmap(raw, np.int16, 'r'); n = len(mm) // 2; step = 5_000_000; off = st_hz - fc
    y = np.empty(n, np.complex64)
    for i in range(0, n, step):
        a = np.asarray(mm[2 * i:2 * min(n, i + step)], np.float64)
        if v: a = a + rng.standard_normal(a.size) * np.sqrt(v / 2)
        a = np.clip(np.round(a), -32768, 32767) / 32767.0
        x = (a[0::2] + 1j * a[1::2])
        k = np.arange(i, i + len(x), dtype=np.float64)
        y[i:i + len(x)] = (x * np.exp(-2j * np.pi * off * k / R)).astype(np.complex64)
    d = max(1, int(R // 1.0e6)); y = resample_poly(y, 1, d).astype(np.complex64) if d > 1 else y
    q = Fr(1488375, 2) / Fr(int(round(R)), d)
    return resample_poly(y, q.numerator, q.denominator).astype(np.complex64)


def wander(y, adev_1s, fc_hz=105e6, seed=7):
    """Inject receiver-crystal frequency wander: white FM with Allan deviation adev_1s at 1 s, applied to the carrier
    (fc_hz) only (the sample-rate part is ~1e-9 x 1 s = negligible for timing). Piecewise-constant frequency per 0.1 s."""
    if not adev_1s: return y
    rng = np.random.default_rng(seed); n = len(y); seg = int(0.1 * FS); m = n // seg + 1
    df = rng.standard_normal(m) * adev_1s * fc_hz * np.sqrt(10)          # white FM: sd over 0.1 s = sd_1s * sqrt(10)
    ph = np.cumsum(np.repeat(df, seg)[:n]) * 2 * np.pi / FS
    return (y * np.exp(1j * ph)).astype(np.complex64)


def lines(y, st_hz, grid_hz=40000.0, grid_ppm=36.0, width_hz=150.0, level_db=44.0, floor_var=None, seed=11, ripple_hz=0.0):
    """Inject the indoor site's 40 kHz line set [M 12-17/18: 120 lines, +22 dB over the floor at 1 Hz bins, 100-200 Hz wide,
    spacing +35..38 ppm off 40.000 kHz]: at every multiple of grid_hz*(1+grid_ppm e-6) within +-400 kHz of the station,
    a narrowband noise line (Gaussian, width_hz rms FM-like spread) with integrated power level_db over the floor
    density x 1 Hz. floor_var = per-sample floor variance (complex) in this stream's units."""
    if floor_var is None: return y
    rng = np.random.default_rng(seed); n = len(y); t = np.arange(n) / FS
    g = grid_hz * (1 + grid_ppm * 1e-6); k0 = int(np.floor((st_hz - 4e5) / g)); k1 = int(np.ceil((st_hz + 4e5) / g))
    out = y.astype(np.complex64).copy(); p_line = floor_var / FS * 10 ** (level_db / 10)      # floor density = var/FS per Hz
    for k in range(k0, k1 + 1):
        off = k * g - st_hz
        if abs(off) > 4e5: continue
        nb = n // 744 + 2; fdev = np.convolve(rng.standard_normal(nb) * width_hz, np.ones(5) / 5, 'same')   # ~100 Hz FM bw
        if ripple_hz: fdev = width_hz * np.cos(2 * np.pi * ripple_hz * np.arange(nb) * 744 / FS + rng.uniform(0, 6.28)) + 0.1 * fdev
        ph = 2 * np.pi * np.cumsum(np.interp(np.arange(n), np.arange(nb) * 744, fdev)) / FS
        out += (np.sqrt(p_line) * np.exp(2j * np.pi * off * t + 1j * ph)).astype(np.complex64)
    return out


def mask_lines(X, f, seed_db=6.0, edge_db=3.0, smooth_bins=9, bridge_hz=100.0, delta=None, protect_hz=180.0):
    """Line mask from MEASURED amplitude, self-limiting width. Per-bin mean power over the frames, smoothed over
    smooth_bins (6 Hz: far narrower than any line, wide enough that noise cannot reach the edge threshold even at N=1),
    against a ±2 kHz running median. A run of bins above edge_db that contains a bin above seed_db is masked whole; runs
    closer than bridge_hz are joined (a ripple-FM'd line has discrete sidebands); ±3 bins guard. Returns (keep,
    n_masked, whitening 1/sqrt(P_bin))."""
    from scipy.ndimage import median_filter, uniform_filter1d, label, binary_closing
    P = (np.abs(X) ** 2).mean(axis=0); Ps = np.fft.fftshift(P); db = FS / len(P); w = int(2000 / db)
    Pm = uniform_filter1d(Ps, smooth_bins, mode='nearest'); med = median_filter(Pm, size=2 * w + 1, mode='nearest')
    seed = Pm > med * 10 ** (seed_db / 10); above = Pm > med * 10 ** (edge_db / 10)
    above = binary_closing(above, structure=np.ones(int(bridge_hz / db) | 1))
    lab, nlab = label(above); bad = np.zeros_like(seed)
    if nlab:
        hit = np.unique(lab[seed]); hit = hit[hit > 0]; bad = np.isin(lab, hit)
    for d in (-3, -2, -1, 1, 2, 3): bad |= np.roll(bad, d)
    if delta is not None:                                   # PROTECT the reference subcarriers: at N<=2 their fixed
        fs_ = np.fft.fftshift(f)                            # pattern reads as a line 6 dB over the data median and
        for sgn in (1, -1):                                 # the mask was eating them (ref_bins_lost 3105 at N=1)
            for j in range(11):
                c = delta + sgn * (546 - 19 * j) * 363.3727
                win = np.abs(fs_ - c) < protect_hz
                bad[win & ~(Pm > med * 10 ** ((seed_db + 3.0) / 10))] = False   # shield from GROWTH only: a strong
                                                                                # line ON a reference stays masked
    Pb = uniform_filter1d(Ps, 5, mode='nearest')
    return np.fft.ifftshift(~bad), int(bad.sum()), np.fft.ifftshift(1.0 / np.sqrt(np.maximum(Pb, 1e-30)))


def mask_report(keep, f, delta=0.0):
    """Per-capture mask record (the lead, 12-18): each masked run as (center Hz, width Hz), total fraction, and how many
    reference-subcarrier bins (at carrier offset delta) fell inside the mask. A reader can tell a notch that ate a
    subcarrier from one that did not."""
    from scipy.ndimage import label
    bad = np.fft.fftshift(~keep); fs_ = np.fft.fftshift(f); lab, n = label(bad); runs = []
    for i in range(1, n + 1):
        idx = np.flatnonzero(lab == i); runs.append((round(float(fs_[idx].mean())), round(float(fs_[idx[-1]] - fs_[idx[0]]))))
    ib, _ = ref_bins(len(keep), delta); lost = int((~keep[ib]).sum())
    return dict(masked_frac=round(float(bad.mean()), 5), n_runs=n, ref_bins_lost=lost, runs=runs)


def rate_walk(y, adev10, seed=5, f_rf=0.0, drift_ppb_s=0.0):
    """Inject SAMPLE-RATE wander: the receiver clock's fractional frequency as a random walk with Allan deviation
    adev10 at tau = 10 s (random-walk FM: ADEV ~ sqrt(tau), so the 1 s step sd is adev10/sqrt(10)*sqrt(3)... we set
    the per-second increment sd so that the computed ADEV(10 s) matches). The signal is resampled on the warped time."""
    if not adev10 and not drift_ppb_s: return y
    rng = np.random.default_rng(seed); n = len(y); T = n / FS; nsec = int(T) + 2
    # random walk in fractional frequency y_k (1 s steps); ADEV of RW FM at tau=m steps: sigma_y(m) = step_sd*sqrt(m/3)... use
    # the empirical normalisation below instead of trusting the formula
    step = rng.standard_normal(nsec); yk = np.cumsum(step)
    m = 10; av = np.sqrt(0.5 * np.mean((yk[2 * m:] - 2 * yk[m:-m] + yk[:-2 * m]) ** 2)) / m   # Allan dev at tau=10 of yk (unit steps)
    yk = yk * (adev10 / av if adev10 else 0.0) + drift_ppb_s * 1e-9 * np.arange(nsec)     # + linear frequency drift
    tgrid = np.arange(nsec); te = np.concatenate([[0.0], np.cumsum(yk[:-1])])                 # time error at each second
    t = np.arange(n) / FS; err = np.interp(t, tgrid, te)                                      # seconds of timing error
    src = (t + err) * FS; i0 = np.clip(np.floor(src).astype(np.int64), 0, n - 2); fr = (src - i0).astype(np.float32)
    out = (y[i0] * (1 - fr) + y[i0 + 1] * fr)
    if f_rf: out = out * np.exp(-2j * np.pi * f_rf * err)        # the SAME oscillator moves the LO by f_rf*eps: coherent
    return out.astype(np.complex64)


def stretch(y, ppm):
    """Resample y so that it runs ppm slower (frame period becomes TF*(1+ppm*1e-6) samples), carrier offset to match."""
    if not ppm: return y
    e = ppm * 1e-6; n = len(y); t = np.arange(int(n / (1 + e)) - 4) * (1 + e)
    i0 = np.floor(t).astype(np.int64); fr = (t - i0).astype(np.float32)
    out = y[i0] * (1 - fr) + y[i0 + 1] * fr                    # linear interp is enough for a small test stretch
    return (out * np.exp(-2j * np.pi * (e * 105e6) * np.arange(len(out)) / FS)).astype(np.complex64)


LF = TF + 64                       # frames cut 64 samples long so tiles overlap at the seams (no gaps for |tau| < 64)


def ref_bins(n, delta=0.0, half=250.0):
    f = np.fft.fftfreq(n, 1 / FS); idx = []
    for r in REFS:
        idx.append(np.nonzero(np.abs(f - r * DSC - delta) < half)[0])
    return np.concatenate(idx), f


def frames(y, N, tau):
    """FFTs of N frames cut at s_k = k*(TF+tau) samples, each advanced by its fractional part. tau = rate in samples/frame."""
    f = np.fft.fftfreq(LF, 1 / FS); X = np.empty((N, LF), np.complex64)
    for k in range(N):
        s = k * (TF + tau); i = int(np.floor(s)); fr = s - i
        X[k] = np.fft.fft(y[i:i + LF]) * np.exp(2j * np.pi * f * fr / FS)
    return X, f


EDGES = (129.4e3, 198.4e3)          # HD primary sideband inner/outer edges (subcarriers 356 and 546 x 363.37 Hz)


def carrier_by_edges(P, f, keep, Wf=3000.0, band=2000.0):
    """Carrier offset from the HD sidebands' four edges in the mean power spectrum (lines masked): for each candidate
    delta, the sum over the four edges of (mean P inside the sideband) - (mean P outside) over `band` Hz each side.
    Thousands of bins per band, so robust at any level where the fold can work. Returns (delta, contrast, unique)."""
    fs_ = np.fft.fftshift(f); Ps = np.fft.fftshift(P * keep); Ks = np.fft.fftshift(keep.astype(float))
    cP = np.concatenate([[0], np.cumsum(Ps)]); cK = np.concatenate([[0], np.cumsum(Ks)])
    def mean_between(lo, hi):
        i0 = np.searchsorted(fs_, lo); i1 = np.searchsorted(fs_, hi)
        n = cK[i1] - cK[i0]; return np.where(n > 0, (cP[i1] - cP[i0]) / np.maximum(n, 1), 0.0)
    dg = np.arange(-Wf, Wf + 1, 10.0); S = np.zeros(len(dg))
    for sgn in (1, -1):
        for e, inside_is_above in ((EDGES[0], True), (EDGES[1], False)):
            c = sgn * e + dg
            if sgn < 0: inside_is_above = not inside_is_above
            above = mean_between(c, c + band); below = mean_between(c - band, c)
            S += (above - below) if inside_is_above else (below - above)
    j = int(np.argmax(S)); return float(dg[j]), float(S[j] / (np.median(np.abs(S)) + 1e-30)), unique(S - np.median(S), j, 15)


def acquire(y, N, tau0, W_samp, Wf=3000.0):
    """Frequency-only acquisition. (1) line mask from measured amplitude; (2) carrier offset delta from the sideband
    EDGES of the mean power spectrum; (3) rate tau (samples per frame) from the phase slope of the whitened
    consecutive-frame cross-spectrum on the reference bins at delta, searched tau0 +- W_samp."""
    X, f = frames(y, N, tau0); P = (np.abs(X) ** 2).mean(axis=0)
    keep, nbad, wht = mask_lines(X, f) if MASK else (np.ones(LF, bool), 0, np.ones(LF))
    delta, dc, ud = carrier_by_edges(P, f, keep)
    C = (X[1:] * np.conj(X[:-1])).sum(axis=0) * keep * wht ** 2; del X
    ib, _ = ref_bins(LF, delta); Cr = C[ib]; fr = f[ib]
    grid = np.arange(-W_samp, W_samp + 0.025, 0.05)
    g = np.array([np.abs(np.sum(Cr * np.exp(2j * np.pi * fr * t / FS))) for t in grid])
    k = int(np.argmax(g)); return delta, tau0 + grid[k], dc, float(g[k] / np.median(g)), ud, unique(g - np.median(g), k, 60)


def unique(v, j, excl):
    """best is unique if no other value outside +-excl indices of it reaches 80 % of it"""
    m = np.ones(len(v), bool); m[max(0, j - excl):j + excl + 1] = False
    return bool(not m.any() or v[m].max() < 0.8 * v[j])


def fold(y, N, tau, delta):
    """Coherent fold at period TF+tau. nu (carrier step per frame, mod 1) by FFT over k on the reference bins; tau refined
    over +-0.5 samples/frame in steps of 0.4/N (end-to-end drift error <= 0.2 sample) by applying the extra delay as a
    phase ramp (no re-FFT). Returns (folded spectrum over LF, nu, tau, contrast, f, unique)."""
    X, f = frames(y, N, tau); ib, _ = ref_bins(LF, delta)
    if MASK and N > 1:
        keep, _, wht = mask_lines(X, f, delta=delta); ib = ib[keep[ib]]
    Xr = X[:, ib]; fr = f[ib]; L = max(64, 8 * N)
    if MASK and N > 1: Xr = Xr * wht[ib][None, :]
    k = np.arange(N)[:, None]; grid = np.arange(-3.0, 3.0 + 1e-9, 0.4 / N) if N > 1 else np.array([0.0]); best = (-1,); pk = []  # +-3: sidebands fringe every ~2.3 samples; best = (-1,); pk = []
    for dt in grid:
        P = (np.abs(np.fft.fft(Xr * np.exp(2j * np.pi * fr[None, :] * k * dt / FS), L, axis=0)) ** 2).sum(axis=1)
        j = int(np.argmax(P)); pk.append(P[j])
        if P[j] > best[0]: best = (P[j], j / L, dt, float(P[j] / np.median(P)))
    _, nu, dt, sc = best; uq = unique(np.array(pk) - np.median(pk), int(np.argmax(pk)), max(3, int(0.6 / (0.4 / N)) + 1))
    ph = np.exp(-2j * np.pi * nu * np.arange(N))
    Yb = np.zeros(LF, np.complex128)
    for i in range(N): Yb += X[i] * np.exp(2j * np.pi * f * i * dt / FS) * ph[i]
    if MASK and N > 1: Yb = Yb * keep; LAST_MASK.clear(); LAST_MASK.update(mask_report(keep, f, delta))   # NOTCH before decode; N=1 is the stock path, unmasked
    return Yb / N, nu, tau + dt, sc, f, uq


def fold_tracked(y, N, tau, delta, n_iter=4, max_shift_hz=8.0):
    """Phase-and-frequency tracking fold (Survey, 12-18; replaces the shelved phase-only hd_fold7.fold_tracked). The
    standard fold supplies tau, nu, the mask and its uniqueness; then each frame is re-registered against the fold of
    the OTHER frames on the reference windows: a carrier shift s_k (quarter-bin steps, 0.17 Hz, from a 4x zero-padded
    FFT so the shifted spectrum is EXACT, not interpolated) and a phase phi_k. Tracks the station's carrier through
    the receiver's LO wander (f_RF x eps, 143x the sample-rate term). Caveat for the gate: aligning each frame to the
    others always RAISES coherence, so the tracked coherence is biased and must be judged against a null."""
    Yb0, nu, tau, sc, f, uq = fold(y, N, tau, delta)
    if N < 2: return Yb0, nu, tau, sc, f, uq
    ib, _ = ref_bins(LF, delta)
    # 4x padded spectra, frame k advanced by its fractional cut (as frames() does), as complex64
    P4 = np.empty((N, 4 * LF), np.complex64); f4 = np.fft.fftfreq(4 * LF, 1 / FS) * 1.0
    for k in range(N):
        sk = k * (TF + tau); i = int(np.floor(sk)); frac = sk - i
        x = np.zeros(4 * LF, np.complex64); x[:LF] = y[i:i + LF]
        P4[k] = np.fft.fft(x) * np.exp(2j * np.pi * f4 * frac / FS)
    del x
    Smax = int(round(max_shift_hz / (FS / (4 * LF)))); shifts = np.arange(-Smax, Smax + 1)
    phi = 2 * np.pi * nu * np.arange(N); sh = np.zeros(N, int)
    def frame_on(k, s_, idx): return P4[k][(4 * idx - s_) % (4 * LF)]
    # sequential initialisation: frame k against the ALIGNED frame k-1 (a drift path), so the first fold-of-others is sane
    for k in range(1, N):
        ref = frame_on(k - 1, sh[k - 1], ib) * np.exp(-1j * phi[k - 1]); best = (-1.0, 0, 0.0)
        for s_ in shifts:
            c = np.vdot(ref, frame_on(k, s_, ib))
            if abs(c) > best[0]: best = (abs(c), int(s_), float(np.angle(c)))
        sh[k] = best[1]; phi[k] = best[2]
    for _ in range(n_iter):
        Fr_ = np.stack([frame_on(k, sh[k], ib) * np.exp(-1j * phi[k]) for k in range(N)])
        S = Fr_.sum(axis=0)
        for k in range(N):
            ref = S - Fr_[k]; best = (-1.0, 0, 0.0)
            for s_ in shifts:
                c = np.vdot(ref, frame_on(k, s_, ib))
                if abs(c) > best[0]: best = (abs(c), int(s_), float(np.angle(c)))
            sh[k] = best[1]; phi[k] = best[2]
    Fr_ = np.stack([frame_on(k, sh[k], ib) * np.exp(-1j * phi[k]) for k in range(N)]); S = Fr_.sum(axis=0)
    coh = float(np.abs(S).sum() / np.abs(Fr_).sum(axis=(0, 1)))
    allidx = np.arange(LF); Yb = np.zeros(LF, np.complex128)
    for k in range(N): Yb += frame_on(k, sh[k], allidx) * np.exp(-1j * phi[k])
    Yb /= N
    if MASK:
        kp, _, _ = mask_lines(np.stack([frame_on(k, sh[k], allidx) for k in range(N)]), f, delta=delta); Yb = Yb * kp
        LAST_MASK.clear(); LAST_MASK.update(mask_report(kp, f, delta))
    LAST_TRACK.clear(); LAST_TRACK.update(dict(coh=round(coh, 4), shift_hz=[round(float(v * FS / (4 * LF)), 2) for v in sh],
                                              phase_cyc=[round(float(v / (2 * np.pi)), 3) for v in phi]))
    del P4
    return Yb, nu, tau, sc, f, uq


def tile(Yb, f, nu, tau, T):
    out = np.zeros(int(np.ceil(T * (TF + tau))) + LF, np.complex64)
    for m in range(T):
        s = m * (TF + tau); i = int(np.floor(s)); fr = s - i
        out[i:i + LF] = np.fft.ifft(Yb * np.exp(-2j * np.pi * f * fr / FS)) * np.exp(2j * np.pi * nu * m)
    return out[:int(T * (TF + tau))]


def nrsc5(y, tag):
    D = tempfile.mkdtemp(prefix='hdf2_', dir='/dev/shm'); fn = os.path.join(D, tag + '.cf32'); lg = os.path.join(D, tag + '.log')
    y.tofile(fn)
    with open(lg, 'w') as fh:
        subprocess.run([NRSC5, '-r', fn, '-o', '/dev/null', '-t', 'raw', '-l', '1', '0'], stderr=fh, stdout=subprocess.DEVNULL, timeout=900)
    L = open(lg).read().splitlines(); os.remove(fn); os.remove(lg); os.rmdir(D)
    blk = [l.split() for l in L if l.startswith('HDT BLK')]
    return dict(sync=any('Synchronized' in l for l in L), blocks=[(int(b[2]), int(b[3]), float(b[4])) for b in blk],
                n_fed=len(y) // BLK)


def match_err(fold_blocks, clean_blocks, sgn):
    """median offset of each folded block from the nearest clean block (same stream coordinates: tile m <-> frame m)"""
    c = np.array([a + sgn * sl for _, a, sl in clean_blocks], float); e = []
    for _, a, sl in fold_blocks:
        p = a + sgn * sl; j = int(np.argmin(np.abs(c - p)))
        if abs(c[j] - p) < BLK / 4: e.append(p - c[j])
    return (float(np.median(e)), float(np.std(e)), len(e)) if e else (None, None, 0)


def clean_sd(blocks, sgn):
    a = np.array([x[1] + sgn * x[2] for x in blocks], float); k = np.round((a - a[0]) / BLK)
    return float(np.std(a - np.polyval(np.polyfit(k, a, 1), k)))


if __name__ == '__main__':
    a = sys.argv; raw, R, fc, st, xdb, tdb, fl = a[1], float(a[2]), float(a[3]), a[4], float(a[5]), float(a[6]), float(a[7])
    opt = lambda k, d: type(d)(a[a.index(k) + 1]) if k in a else d
    Ns = [int(x) for x in opt('--n', '1,2,4').split(',')]; seed = opt('--seed', 1); W = opt('--search-ppm', 0.0)
    inj = opt('--inject-ppm', 0.0); st_hz = float(st) * 1e6; adv = opt('--adev', 0.0); ldb = opt('--lines-db', 0.0); MASK = '--mask' in a; rip = opt('--ripple-hz', 0.0); rw = opt('--rate-rw-adev10', 0.0); LO = '--lo' in a; TRACK = '--track' in a; dr = opt('--drift-ppb-s', 0.0)
    clean = wander(stretch(channelize(raw, R, fc, st_hz, 0.0, None), inj), adv)
    tr = nrsc5(clean, 'clean'); out = dict(station=st, target=tdb, inject_ppm=inj, adev=adv, lines_db=ldb, ripple_hz=rip, rate_rw_adev10=rw, drift_ppb_s=dr, lo_coherent=LO, track=TRACK, mask=MASK, clean_sync=tr['sync'], clean_blocks=len(tr['blocks']))
    if len(tr['blocks']) < 8: print(json.dumps(out | {'error': 'clean decode too short for truth'})); sys.exit(1)
    sgn = min((1, -1), key=lambda g: clean_sd(tr['blocks'], g)); out |= dict(sgn=sgn, clean_sd_samp=round(clean_sd(tr['blocks'], sgn), 3))
    rng = np.random.default_rng(seed); v = noise_var_counts(xdb, tdb, fl, R)
    noisy = rate_walk(wander(stretch(channelize(raw, R, fc, st_hz, v, rng), inj), adv), rw, f_rf=st_hz if LO else 0.0, drift_ppb_s=dr)
    if ldb:
        fv = (10 ** (fl / 10) * R + v / 32767.0 ** 2) * (FS / R)
        noisy = lines(noisy, st_hz, level_db=ldb, floor_var=fv, ripple_hz=rip)
    tau0 = opt('--tau0-ppm', 0.0) * 1e-6 * TF; Wsamp = W * 1e-6 * TF
    res = []
    for N in Ns:
        if (N - 1) * (TF + abs(tau0) + Wsamp) + LF + 1 > len(noisy): continue
        delta, tau, dcon, pc, ud, ut = acquire(noisy, N, tau0, Wsamp) if N > 1 else (0.0, tau0, None, None, None, None)
        Yb, nu, tau, sc, f, un = (fold_tracked if TRACK else fold)(noisy, N, tau, delta)
        r = nrsc5(tile(Yb, f, nu, tau, 4), 'f%d' % N)
        row = dict(N=N, unique_delta=ud, unique_rate=ut, unique_fold=un, delta_hz=delta, delta_contrast=dcon and round(dcon, 2), nu=round(nu, 4), rate_ppm=round(tau / TF * 1e6, 4), pair_contrast=pc and round(pc, 2), score=round(sc, 2),
                   sync=r['sync'], blocks=len(r['blocks']), fed=r['n_fed'], mask=dict(LAST_MASK) if (MASK and N > 1) else None, track=dict(LAST_TRACK) if (TRACK and N > 1) else None)
        if len(r['blocks']) >= 4:
            e, s_, n_ = match_err(r['blocks'], tr['blocks'], sgn)
            if e is not None: row |= dict(err_us=round(e / FS * 1e6, 3), within_sd_us=round(s_ / FS * 1e6, 3), matched=n_)
        res.append(row)
    out['folds'] = res; print(json.dumps(out))
