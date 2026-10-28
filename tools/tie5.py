"""run5 PHC tie per HF epoch (Survey, 2026-10-16).  Per epoch: 4 consecutive all-HF chunks (30.048 MHz, tuner mode).
Comb: 32 kHz PEROUT, odd harmonics n*32 kHz (spacing 64 kHz).  At a reference sample i_ref the line phases follow
  phi_n = const + s*2*pi*f_n*tau,   tau = (PHC time of i_ref) - (comb epoch)  mod P = 1/64 kHz = 15.625 us
(s = +-1, the spectrum orientation, fixed by the within-epoch chunk-to-chunk advance).  tau from a periodogram over
tau then LSQ refinement on the unwrapped residuals.  Per chunk too, so the internal scatter is measured.
SDP0: the envelope (comb power is SDP0-state dependent) folded on 1 s at 2-sample resolution -> transition sample.
usage: tie5.py RUNDIR EPOCHDIR OUT.jsonl"""
import numpy as np, json, sys, glob, os
run, edir, outp = sys.argv[1:4]
SHK, SHN = (map(int, sys.argv[4].split('/')) if len(sys.argv) > 4 else (0, 1))
S_FIXED = int(sys.argv[5]) if len(sys.argv) > 5 else None
D0REF = os.environ.get('TIE5_D0REF', '1') != '0'   # 2026-10-18: refine d0 to the line-power peak (TIE5_D0REF=0 = the run5 original)
m = json.load(open(os.path.join(run, 'meta.json'))); FS = m['FS']; CH = m['CHUNK']; eps = m['dongle_eps_ppm_from_pilot'] * 1e-6
FC = m['epoch']['fc_hz']; F0 = 32000.0; P = 1 / (2 * F0); N0 = int(round(FC / F0))
NS = np.array([n for n in range(N0 - 27, N0 + 28) if n % 2 == 1 and n != N0])   # odd harmonics within +-0.86 MHz, not DC
def bb(n, d0=0.0, e=None): e = eps if e is None else e; return (n * F0 / (1 + e) - FC) + d0           # baseband Hz in dongle time (+ tuner/LO offset d0)
def load(f): x = np.fromfile(f, np.uint8).astype(np.float32) - 127.5; return (x[0::2] + 1j * x[1::2]).astype(np.complex64)
def lines(x, iref, d0, e=None):
    """complex amplitude of each line, phase referenced to sample iref (Hann window).  Phase argument reduced mod 1 cycle
    in float64 before the complex64 exp, so float32 never sees a large phase."""
    i = np.arange(x.size, dtype=np.float64) - iref; xw = x * np.hanning(x.size).astype(np.float32)
    out = []
    for n in NS:
        cyc = (bb(n, d0, e) / FS) * i; cyc -= np.floor(cyc)
        out.append(np.dot(xw, np.exp(-2j * np.pi * cyc.astype(np.float32)).astype(np.complex64)))
    return np.array(out, dtype=np.complex128)
def solve_tau(z, s):
    fn = NS * F0 - N0 * F0; ph = np.angle(z); a = np.abs(z); w = a ** 2
    taus = np.arange(0, P, 1e-9)
    S = np.abs((w[None, :] * np.exp(1j * (ph[None, :] - s * 2 * np.pi * fn[None, :] * taus[:, None]))).sum(1))
    t0 = taus[np.argmax(S)]
    r = np.angle(np.exp(1j * (ph - s * 2 * np.pi * fn * t0))); r = r - np.angle(np.sum(w * np.exp(1j * r)))
    # weighted LSQ slope of residual phase vs fn
    A = np.c_[np.ones_like(fn), s * 2 * np.pi * fn]; W = np.sqrt(w)
    c, *_ = np.linalg.lstsq(A * W[:, None], r * W, rcond=None)
    res = r - A @ c
    return (t0 + c[1]) % P, float(np.sqrt(np.sum(w * res ** 2) / np.sum(w))), a
def find_d0(x):
    X = np.fft.fft(x[:CH] * np.hanning(CH)); fr = np.fft.fftfreq(CH, 1 / FS); P2 = np.abs(X) ** 2
    ds = []
    for n in NS:
        f = bb(n); k = (fr > f - 3000) & (fr < f + 3000); j = np.where(k)[0][np.argmax(P2[k])]; ds.append(fr[j] - f)
    ds = np.array(ds); return float(np.median(ds)), ds
files = sorted(glob.glob(os.path.join(edir, '*.u8'))); n0s = np.array([int(os.path.basename(f)[:-3]) for f in files])
groups = np.split(np.arange(len(files)), np.where(np.diff(n0s) != CH)[0] + 1)
fo = open(outp, 'w'); S_SIGN = S_FIXED
for gidx, gi in enumerate(groups):
    if len(gi) < 4 or gidx % SHN != SHK: continue
    x = np.concatenate([load(files[i]) for i in gi]); start = int(n0s[gi[0]]); L = x.size; iref = L // 2
    d0, ds = find_d0(x); d0_raw = d0
    # CORRECTED 2026-10-18 (Survey): find_d0 is an argmax on ONE chunk (1.95 Hz bins) and lands up to ~0.6 Hz off the
    # line-power peak, and tau is FIRST-ORDER sensitive to d0 (~10 ns/Hz on a NewHat run5 epoch, 1-2 ns/Hz on MadHat;
    # mechanism unproven).  Refine to the parabolic peak of sum|z|^2 on a 0.1 Hz grid over +-1.5 Hz.
    d0_edge = False
    if D0REF:   # each line mixed down ONCE and summed in 2048-sample blocks; a d0 shift is then a per-block rotation (lead's method)
        Bk = 2048; nb = x.size // Bk; i_ = np.arange(x.size, dtype=np.float64) - x.size // 2; xw = x * np.hanning(x.size).astype(np.float32)
        tb = (np.arange(nb) * Bk + Bk / 2 - x.size // 2) / FS; Y = np.empty((len(NS), nb), np.complex128)
        for q, n in enumerate(NS):
            cyc = (bb(n, d0) / FS) * i_; cyc -= np.floor(cyc)
            Y[q] = (xw * np.exp(-2j * np.pi * cyc.astype(np.float32)).astype(np.complex64))[:nb * Bk].reshape(nb, Bk).sum(1)
        g = np.arange(-1.5, 1.5 + 0.05, 0.1); pw = (np.abs(Y @ np.exp(-2j * np.pi * g[None, :] * tb[:, None])) ** 2).sum(0); k = int(np.argmax(pw))
        d0_edge = k in (0, g.size - 1)
        if not d0_edge:
            a_, b_, c_ = pw[k - 1], pw[k], pw[k + 1]; d0 = float(d0 + g[k] + 0.1 * 0.5 * (a_ - c_) / (a_ - 2 * b_ + c_))
        else: d0 = float(d0 + g[k])
    z = lines(x, iref, d0)
    # DETECTION at the COARSE d0 (lead, 2026-10-18): d0_ref MAXIMISES sum|z|^2, so on a weak or absent comb it selects a noise
    # peak and lifts snr/nlines; d0_ref is for timing only.  Identical to the run5 original when D0REF is off.
    zr = z if not D0REF else lines(x, iref, d0_raw)
    snr = 20 * np.log10(np.abs(zr) / np.median(np.abs(lines(x, iref, d0_raw + 20000.0))))   # off-grid control 20 kHz away
    # per chunk, each referenced to its OWN centre: tau must advance by -T_chunk*eps_true (mod P) chunk to chunk.
    # The sign of that advance against the pilot's eps fixes the spectrum orientation (a wrong s reverses it).
    cc = [lines(x[k * CH:(k + 1) * CH], CH // 2, d0) for k in range(len(gi))]
    if S_SIGN is None:
        pred = -(CH / FS) * eps; best = []
        for s_ in (1, -1):
            tc = np.unwrap(np.array([solve_tau(q, s_)[0] for q in cc]) * 2 * np.pi / P) * P / (2 * np.pi)
            adv = np.mean(np.diff(tc)); best.append((abs(adv - pred), s_, adv))
        best.sort(); S_SIGN = best[0][1]
        print(f"orientation s={S_SIGN}: advance/chunk {best[0][2]*1e9:+.1f} ns vs predicted {pred*1e9:+.1f} (other sign {best[1][2]*1e9:+.1f})")
    tc = np.unwrap(np.array([solve_tau(q, S_SIGN)[0] for q in cc]) * 2 * np.pi / P) * P / (2 * np.pi)
    tcen = (np.arange(len(gi)) * CH + CH // 2) / FS
    adv, _ = np.polyfit(tcen, tc, 1); eps_tie = -adv            # dongle scale against the PHC-borne comb
    z = lines(x, iref, d0); tau, rms, a = solve_tau(z, S_SIGN)   # line placement: pilot eps + measured d0 (d0 absorbs the common shift)
    dc = tc - np.polyval([adv, _], tcen)          # per-chunk residuals about the within-epoch line: tie precision
    tau_ext = np.polyval([adv, _], iref / FS) % P  # cross-check: chunk line extrapolated to iref
    # SDP0 transition: envelope at 2-sample bins folded on nominal 1 s (in dongle samples)
    B = 2; p = np.abs(x) ** 2; nb = p.size // B; env = p[:nb * B].reshape(nb, B).mean(1)
    NB = FS // B; k = nb // NB * NB
    if k >= NB:
        prof = env[:k].reshape(-1, NB).mean(0); sm = np.convolve(np.r_[prof, prof[:200]], np.ones(200) / 200, 'valid')[:NB]
        hi = sm > np.median(sm); edges = np.where(np.diff(hi.astype(int)) != 0)[0]
        rise = [int(e) for e in edges if not hi[e] and hi[(e + 1) % NB]]
        rise_s = start + (rise[0] * B + 100 * B if rise else -1)
    else: rise_s = None
    row = dict(d0_raw_hz=d0_raw, d0_ref=D0REF, d0_edge=bool(d0_edge), eps_tie_ppm=eps_tie*1e6, tau_ext_ns=tau_ext*1e9, n0=start, nch=len(gi), iref=start + iref, tau_ns=tau * 1e9, rms_rad=rms, chunk_dev_ns=[round(v * 1e9, 3) for v in dc],
               d0_hz=d0, d0_sd=float(np.std(ds)), snr_med_db=float(np.median(snr)), nlines=int((snr > 10).sum()), sdp0_rise_sample=rise_s)
    fo.write(json.dumps(row) + '\n'); fo.flush()
    print(f"n0 {start}: tau {tau*1e9:9.3f} ns  rms {rms:.3f} rad  chunks {' '.join(f'{v*1e9:+.2f}' for v in dc)}  d0 {d0:+.1f}±{np.std(ds):.1f} Hz  eps_tie {eps_tie*1e6:+.4f} ppm  sdp0 rise {rise_s}  snr {np.median(snr):.1f} dB ({(snr>10).sum()}/{len(NS)})")
