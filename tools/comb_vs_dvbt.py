#!/usr/bin/env python3
"""comb_vs_dvbt.py FILE.cs16 FC_HZ [--rate 9142857.14] [--block-symbols 26]: in ONE capture, the watermark comb and a DVB-T
multiplex measured against the same receiver clock (Caleb, 2026-12-08).
COMB: lines on the m = 0 grid (exact multiples of 32 kHz; the i226's sidebands are at +-12 kHz and are not used) with a peak
20 dB over their local median. Each line's phase per block (a DFT at its frequency) is unwrapped and fitted with a straight
line: the slope is the line's frequency; the residual is its phase wander. (1) The line frequencies' offsets from the
nominal grid, fitted against RF frequency: the slope is (comb clock - receiver clock), i.e. the receiver's rate against the
comb, without using the intercept (which carries the receiver's tuning offset). (2) Per block, the phase residuals fitted
against baseband frequency: the slope is the comb's timing wander against the receiver's sample clock (common phase = LO).
DVB-T: dvbt_timing.analyse; its per-symbol residuals averaged in the same blocks.
Prints rates in ppb and timing wander in ns; no absolute delay is printed."""
import sys, argparse, importlib.util, os
import numpy as np
sp = importlib.util.spec_from_file_location("dvbt_timing", os.path.join(os.path.dirname(os.path.abspath(__file__)), "dvbt_timing.py"))
D = importlib.util.module_from_spec(sp); sp.loader.exec_module(D)
ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("file"); ap.add_argument("fc", type=float)
ap.add_argument("--rate", type=float, default=64e6 / 7); ap.add_argument("--block-symbols", type=int, default=26)
ap.add_argument("--min-db", type=float, default=20.0)
A = ap.parse_args(); fs, fc = A.rate, A.fc; N, G = 8192, 256; L = N + G; B = A.block_symbols * L
raw = np.fromfile(A.file, dtype=np.int16).astype(np.float32); x = ((raw[0::2] + 1j * raw[1::2]) / 32768).astype(np.complex64); del raw
# DVB-T first
dv = D.analyse(x, fs, N, G, bands=(7.61e6,), verbose=False)
b0 = dv["bands"][0]; res = b0["res"]; om = b0["omega"]
nblk = len(x) // B
blk = (om // B).astype(int); ok = blk < nblk
td = np.array([res[ok][blk[ok] == b].mean() if np.any(blk[ok] == b) else np.nan for b in range(nblk)]) / fs * 1e9
# comb lines on the m = 0 grid: find them in a long FFT
n2 = 1 << int(np.floor(np.log2(len(x)))); w = np.hanning(n2).astype(np.float32)
P = np.abs(np.fft.fftshift(np.fft.fft(x[:n2] * w))) ** 2; f = np.fft.fftshift(np.fft.fftfreq(n2, 1 / fs)); df = fs / n2
cand = []
for nn in range(int((fc - 0.49 * fs) // 32000) + 1, int((fc + 0.49 * fs) // 32000) + 1):
    fb = nn * 32000 - fc; j = int(round((fb - f[0]) / df)); h = int(80 / df); g = int(3000 / df)
    if j - g < 0 or j + g >= n2: continue
    seg = P[j - h:j + h + 1]; i = int(np.argmax(seg)); snr = 10 * np.log10(seg[i] / np.median(P[j - g:j + g]))
    if snr >= A.min_db: cand.append((nn, f[j - h + i], snr))
# the m = 0 grid offset is common to all such lines (the receiver's tuning and scale); keep lines within 5 Hz of the median offset
off0 = np.median([c[1] - (c[0] * 32000 - fc) for c in cand])
cand = [c for c in cand if abs(c[1] - (c[0] * 32000 - fc) - off0) < 5.0]
t = np.arange(len(x)) / fs
ph = np.empty((len(cand), nblk)); freq = np.empty(len(cand)); snrs = np.array([c[2] for c in cand]); nns = np.array([c[0] for c in cand])
tb = (np.arange(nblk) * B + B / 2) / fs
for i, (nn, f0, snr) in enumerate(cand):
    V = (x[:nblk * B].reshape(nblk, B) * np.exp(-2j * np.pi * f0 * t[:nblk * B]).reshape(nblk, B).astype(np.complex64)).sum(axis=1)
    p = np.unwrap(np.angle(V)); c = np.polyfit(tb, p, 1)
    freq[i] = f0 + c[0] / (2 * np.pi); ph[i] = p - np.polyval(c, tb)
F = nns * 32000.0; offs = freq - (F - fc); wts = 10 ** (snrs / 10)
fb = F - fc
# PRIMARY: guard-band lines only. In-band "lines" can be the multiplex's own continual-pilot spectral lines that happen to
# sit near the 32 kHz grid: on ch 22 (2026-12-08) all lines gave -275 ppb against -154 from the guard bands, which agree
# with ch 23 fourteen minutes earlier (-153.7). So in-band lines are reported as a check only.
guard = np.abs(fb) > 3.81e6
def slope_se(xv, yv, wv):
    c, cov = np.polyfit(xv, yv, 1, w=np.sqrt(wv), cov="unscaled")
    r = yv - np.polyval(c, xv); dof = max(len(xv) - 2, 1)
    s2 = np.sum(wv * r ** 2) / dof
    return c[0], np.sqrt(cov[0, 0] * s2)
sg, eg = slope_se(fb[guard], offs[guard], wts[guard]); rho_c = -sg * 1e9; rho_c_se = eg * 1e9
sa, ea = slope_se(fb, offs, wts)
cs = (sa,)
tc = np.empty(nblk)
for b in range(nblk):
    cb = np.polyfit(fb[guard], ph[guard, b], 1, w=np.sqrt(wts[guard])); tc[b] = -cb[0] / (2 * np.pi) * 1e9   # ns, later = positive
print("capture %s, tune %.3f MHz: %d comb lines on the m = 0 grid (%d in the guard bands), offset from the grid %.2f Hz at the tune" % (A.file, fc / 1e6, len(cand), guard.sum(), off0))
print("RATES: receiver vs comb (rho_c, guard-band lines) %+.2f +- %.2f ppb; receiver vs DVB-T (rho_d) %+.2f ppb; so DVB-T vs comb = rho_c - rho_d = %+.2f +- %.2f ppb" % (
    rho_c, rho_c_se, b0["rate_ppb"], rho_c - b0["rate_ppb"], rho_c_se))
print("  check only, all lines incl. in-band: rho_c %+.2f +- %.2f ppb" % (-sa * 1e9, ea * 1e9))
m = np.isfinite(td)
print("TIMING WANDER in %d-symbol blocks (%.1f ms), %d blocks, each series' straight line removed:" % (A.block_symbols, B / fs * 1e3, m.sum()))
print("  DVB-T sd %.3f ns; comb sd %.3f ns; correlation %+.2f; DVB-T minus comb sd %.3f ns" % (np.std(td[m]), np.std(tc[m]), np.corrcoef(td[m], tc[m])[0, 1], np.std(td[m] - tc[m])))
np.savez(A.file.split("/")[-1] + ".combdvbt.npz", td=td, tc=tc, tb=tb, freq=freq, nns=nns, snrs=snrs, offs=offs)
