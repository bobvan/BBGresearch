# Implements REGISTRATION.md (8088bacc). NOAA in-pause carrier-phase resolution from the kept NANO1 captures.
import numpy as np, glob, os, json
from scipy.signal import resample_poly, firwin, filtfilt
D = os.path.expanduser("~/bbg-archive/madhat-gnss-event-20261108/wm"); FS = 2.048e6; FC = 162.55e6; FS2 = 15000.0
def notch(x):
    N = x.size; X = np.fft.fft(x); f = np.fft.fftfreq(N, 1 / FS); P = np.abs(X) ** 2
    o = np.argsort(f); fs_, Ps = f[o], P[o]; w = int(2000 / (FS / N)); k = np.arange(0, N, max(1, w // 4))
    med = np.interp(np.arange(N), k, [np.median(Ps[max(0, i - w):i + w]) for i in k])
    cen = np.array([(c - FC / 1e6) * 1e6 for c in (162.400, 162.425, 162.450, 162.475, 162.500, 162.525, 162.550)])
    near = np.min(np.abs(fs_[:, None] - cen[None, :]), axis=1) < 400
    hot = (Ps > med * 10 ** 2.5) & ~near; hot = np.convolve(hot, np.ones(7), "same") > 0
    Xs = X[o]; Xs[hot] = 0; X2 = np.empty_like(X); X2[o] = Xs; return np.fft.ifft(X2)
def runs_res(z):
    n = int(0.05 * FS2); nb = z.size // n; B = z[:nb * n].reshape(nb, n); t = np.arange(n) / FS2; clean = []
    for b in B:
        F = np.fft.fftfreq(4 * n, 1 / FS2); k = np.argmax(np.abs(np.fft.fft(b, 4 * n))); fh = F[k]
        cf = np.abs(np.sum(b * np.exp(-2j * np.pi * fh * t))) ** 2 / (n * np.sum(np.abs(b) ** 2)); clean.append(cf >= 0.60)
    clean = np.array(clean); d, lens = [], []; i = 0
    while i < nb:
        if not clean[i]: i += 1; continue
        j = i
        while j < nb and clean[j]: j += 1
        if j - i >= 2:
            r = z[i * n:j * n]; tt = np.arange(r.size) / FS2
            F = np.fft.fftfreq(8 * r.size, 1 / FS2); fr = F[np.argmax(np.abs(np.fft.fft(r, 8 * r.size)))]
            ph = np.unwrap(np.angle(r * np.exp(-2j * np.pi * fr * tt))); h = r.size // 2; tm = tt[-1] / 2
            p1 = np.polyval(np.polyfit(tt[:h], ph[:h], 1), tm); p2 = np.polyval(np.polyfit(tt[h:], ph[h:], 1), tm)
            d.append(p1 - p2); lens.append((j - i) * 0.05)
        i = j
    return np.array(d), np.array(lens), int(clean.sum()), nb
out = {}
for ch in (162.425, 162.550):
    D_all, L_all, nc, nbt = [], [], 0, 0
    for p in sorted(glob.glob(D + "/*wm-162.55.iq")):
        a = np.fromfile(p, np.uint8).astype(np.float32) - 127.5; x = (a[0::2] + 1j * a[1::2]).astype(np.complex128); x -= x.mean()
        x = notch(x); x = x * np.exp(-2j * np.pi * (ch * 1e6 - FC) / FS * np.arange(x.size))
        z = resample_poly(x, 15, 2048)          # its anti-alias filter IS the ±7.5 kHz band-limit (DEVIATION.txt)
        d, L, c, nb = runs_res(z); D_all += list(d); L_all += list(L); nc += c; nbt += nb
    d = np.array(D_all); sphi = float(np.std(d) / 2) if d.size > 1 else float("nan"); st = sphi / (2 * np.pi * ch * 1e6)
    out[ch] = dict(n_runs=int(d.size), clean_block_frac=round(nc / nbt, 3), median_run_s=float(np.median(L_all)) if L_all else None,
                   sigma_phi_rad=round(sphi, 4), sigma_t_ps=round(st * 1e12, 1), dynamic_range_decades=round(float(np.log10((1 / (ch * 1e6)) / st)), 2))
    print(ch, out[ch])
json.dump(out, open("RESULT.json", "w"), indent=1)
