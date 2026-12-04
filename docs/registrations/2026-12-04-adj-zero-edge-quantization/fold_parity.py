#!/usr/bin/env python3
"""Comb family powers at UHF from the FOLDED spectrum (Caleb, 2026-12-04). Reads a file; no hardware.
  fold_parity.py FILE RATE FC KIND(int16|c64|npy) [--top 14]
The fine power spectrum (one FFT of the whole capture, Hann) is folded modulo 64 kHz (twice the PEROUT frequency) on
the RF axis: odd harmonics of 32 kHz land at 32 kHz, even ones at 0, and every sawtooth sideband of order m lands
f_m x m away from its own harmonic. Each fold bin is the MEDIAN over the periods in band (a carrier cannot move a median).
Prints the strongest fold peaks (position, dB over the fold's median) for a human and a script to assign."""
import sys, numpy as np
fn, R, fc, kind = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]; top = int(sys.argv[sys.argv.index("--top") + 1]) if "--top" in sys.argv else 14
if kind == "int16": r = np.fromfile(fn, np.int16)[2 * 65536:]; x = (r[0::2].astype(np.float32) + 1j * r[1::2].astype(np.float32)).astype(np.complex64); del r
elif kind == "c64": x = np.fromfile(fn, np.complex64)[65536:]
else: x = np.load(fn).astype(np.complex64)
P64 = 64000.0; n = len(x); x = x - x.mean(); S = np.abs(np.fft.fft(x * np.hanning(n).astype(np.float32))) ** 2; f = np.fft.fftfreq(n, 1 / R) + fc
keep = np.abs(f - fc) < 0.42 * R; f, S = f[keep], S[keep]; df = R / n
# The comb's own rate: a PHC that is not disciplined puts its lines at n x 32 kHz x (1 + eps); the fold must use THAT
# spacing or it smears (seen 2026-12-04 at adj = 0: the fold's peak fell from 42 to 10 dB). --eps PPM, or --eps scan.
if "--eps" in sys.argv:
    e = sys.argv[sys.argv.index("--eps") + 1]
    if e == "scan":
        best = (0, 0.0)
        for ep in np.arange(-40e-6, 40.01e-6, 0.25e-6):
            g = f / (1 + ep); h = np.bincount(((g % 64000.0) / 4.0).astype(int) % 16000, weights=S, minlength=16000); v = h.max() / np.median(h)
            if v > best[0]: best = (v, ep)
        eps = best[1]
    else: eps = float(e) * 1e-6
    print("  comb rate eps %+.2f ppm" % (eps * 1e6)); f = f / (1 + eps)
bw = 4.0; nb = int(P64 / bw); ph = ((f % P64) / bw).astype(int) % nb; per = np.floor(f / P64).astype(int); per -= per.min(); npz = per.max() + 1
M = np.zeros((npz, nb), np.float32); np.maximum.at(M, (per, ph), S.astype(np.float32))          # per period and phase bin: the max over its fine bins
M[M == 0] = np.nan; fold = np.nanmedian(M, axis=0); fl = np.nanmedian(fold); d = 10 * np.log10(fold / fl)
pk = [i for i in range(nb) if d[i] > 6 and d[i] >= d[i - 1] and d[i] >= d[(i + 1) % nb]]
pk = sorted(pk, key=lambda i: -d[i])[:top]
print("  fold: %d periods, %d phase bins of %.0f Hz, capture %.2f s; peaks (Hz in the 64 kHz period : dB over the fold median):" % (npz, nb, bw, n / R))
print("   " + "  ".join("%7.0f:%.1f" % (i * bw + bw / 2, d[i]) for i in sorted(pk)))
np.save(fn + ".fold.npy", d)
