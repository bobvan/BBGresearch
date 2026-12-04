#!/usr/bin/env python3
"""DC-block run, ARM A analysis (Caleb, 2026-12-04; written after Deviation 3, before reading the arm-A data).
Per capture (wmcap .npy, int16 I/Q, 6.25 MS/s, tuned fc = carrier + 300 kHz):
 * the comb's rate: LonSky's PHC runs free, so its lines are NOT at n x 32 kHz in the X310's time: eps is fitted from
   the strongest odd lines' frequency offsets (line offset = n x 32 kHz x eps);
 * the PHC-second PPS edge: the envelope after notching every comb line (at the fitted spacing), its largest transient;
 * T3/T5: in each HALF of the capture (before the edge, after the edge, 5 ms kept clear of it), each line's power
   above the local floor (median of +-8 kHz around it, the line's own bins excluded); every EVEN line against the mean
   power of its two ODD neighbours; the median over the band in dB = r; delta = atan(10^(r/20)) / (pi f_c);
 * T12: tau_c = comb edge time modulo 15.625 us from the line phases (unit-weighted, at the fitted line frequencies),
   t_p = the PPS edge by the envelope peak refined by a parabola; T12 = wrap(t_p - tau_c). Both from 0.1 s after the
   edge region start, so the common PHC drift cancels.
 * T4: odd-line median level (dBFS) and the sample peak."""
import glob, json, math, os, sys, numpy as np
FS = 6.25e6; C = 32000.0; CELL = 1 / (2 * C)
def load(fn): a = np.load(fn).astype(np.float32); return a[:, 0] + 1j * a[:, 1]
def psd(x, nfft=1 << 20):
    w = np.hanning(nfft); acc = np.zeros(nfft); k = 0
    for i in range(0, len(x) - nfft + 1, nfft // 2): acc += np.abs(np.fft.fftshift(np.fft.fft(x[i:i + nfft] * w))) ** 2; k += 1
    return np.fft.fftshift(np.fft.fftfreq(nfft, 1 / FS)), acc / max(k, 1) / np.sum(w) ** 2 / 32768 ** 2
def fit_eps(x, fc):
    f, p = psd(x); best = []
    for n in range(int((fc - 2.6e6) // C) + 1, int((fc + 2.6e6) // C)):
        if n % 2 == 0: continue
        b = n * C - fc; m = np.abs(f - b) < 600
        if m.any(): j = np.argmax(np.where(m, p, 0)); best.append((p[j], n, f[j] - b))
    best.sort(reverse=True); top = best[:20]
    return float(np.median([d / (n * C) for _, n, d in top]))
def lines(f, p, fc, eps):
    out = {}
    for n in range(int((fc - 2.6e6) // C) + 1, int((fc + 2.6e6) // C)):
        b = n * C * (1 + eps) - fc
        if abs(b) < 60e3: continue
        on = np.abs(f - b) <= 15; loc = (np.abs(f - b) <= 8000) & ~(np.abs(f - b) <= 100)
        if on.any() and loc.any(): out[n] = (p[on].max(), np.median(p[loc]))
    return out
def ratio_db(L):
    rs = []
    for n, (pk, fl) in L.items():
        if n % 2 or (n - 1) not in L or (n + 1) not in L: continue
        e = pk - fl; o = 0.5 * ((L[n - 1][0] - L[n - 1][1]) + (L[n + 1][0] - L[n + 1][1]))
        if e > 0 and o > 0: rs.append(10 * math.log10(e / o))
    return float(np.median(rs)) if rs else float("nan"), len(rs)
def edge(x, fc, eps):
    X = np.fft.fft(x); f = np.fft.fftfreq(len(x), 1 / FS) + fc; d = np.abs(((f / (1 + eps) + C / 2) % C) - C / 2); X[d < 300] = 0
    e = np.abs(np.fft.ifft(X)); k = int(np.argmax(e))
    if 0 < k < len(e) - 1:
        y0, y1, y2 = e[k - 1], e[k], e[k + 1]; den = y0 - 2 * y1 + y2; kk = k + (0.5 * (y0 - y2) / den if den else 0)
    else: kk = k
    return kk, float(e[k] / np.median(e))
def tau_c(x, fc, eps):
    t = np.arange(len(x)) / FS
    fr = np.array([n * C * (1 + eps) for n in range(int((fc - 2.6e6) // C) + 1, int((fc + 2.6e6) // C)) if n % 2 and abs(n * C * (1 + eps) - fc) > 60e3])
    z = np.array([np.exp(-2j * np.pi * (fn - fc) * t) @ x for fn in fr]); w = z / np.abs(z)
    g = np.linspace(-CELL / 2, CELL / 2, 4001); s = np.abs(np.exp(2j * np.pi * np.outer(g, fr / (1 + eps))) @ w)
    k = int(np.argmax(s)); fine = np.linspace(g[k] - 2 * (g[1] - g[0]), g[k] + 2 * (g[1] - g[0]), 2001)
    sf = np.abs(np.exp(2j * np.pi * np.outer(fine, fr / (1 + eps))) @ w); j = int(np.argmax(sf))
    return float(fine[j]), float(sf[j] / len(fr))
wrap = lambda v: (v + CELL / 2) % CELL - CELL / 2
if __name__ == "__main__":
    rows = []
    for fn in sorted(glob.glob(os.path.join(sys.argv[1], "*_x310.npy"))):
        fc = 5.3e6 if "_5p000" in fn else 10.3e6; x = load(fn); eps = fit_eps(x, fc); k, pr = edge(x, fc, eps)
        g = int(0.005 * FS); a, b = x[:max(int(k) - g, 0)], x[int(k) + g:]
        r = {}
        for lab, seg in (("before", a), ("after", b)):
            if len(seg) < (1 << 20): r[lab] = (float("nan"), 0); continue
            f, p = psd(seg); r[lab] = ratio_db(lines(f, p, fc, eps))
        s0 = max(int(k) - int(200e-6 * FS), 0); seg = x[s0:s0 + int(0.1 * FS)]; tc, coh = tau_c(seg, fc, eps); kk, _ = edge(seg[:int(400e-6 * FS)], fc, eps)
        t12 = wrap(kk / FS - tc)
        f, p = psd(x); L = lines(f, p, fc, eps); odd = np.median([10 * math.log10(v[0]) for n, v in L.items() if n % 2])
        rows.append(dict(file=os.path.basename(fn), fc=fc, eps_ppm=eps * 1e6, edge_ms=k / FS * 1e3, pulse_ratio=pr, r_before=r["before"][0], r_after=r["after"][0],
                         n_even=r["after"][1], t12_ns=t12 * 1e9, comb_coh=coh, odd_dbfs=float(odd), peak=float(np.abs(x).max() / 32768)))
        q = rows[-1]; print("%-32s eps %+.2f ppm edge %.1f ms (x%.0f) | even-odd before %.1f after %.1f dB (n %d) | T12 %+.2f ns coh %.2f | odd %.1f dBFS pk %.3f" % (
            q["file"][:32], q["eps_ppm"], q["edge_ms"], q["pulse_ratio"], q["r_before"], q["r_after"], q["n_even"], q["t12_ns"], q["comb_coh"], q["odd_dbfs"], q["peak"]))
    json.dump(rows, open(os.path.join(sys.argv[1], "analysis_armA.json"), "w"), indent=1, default=float)
