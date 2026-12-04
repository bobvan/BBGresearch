#!/usr/bin/env python3
"""corner_lines.py FILE.c64 RATE FC OUT.npy : level (dB re full scale) of each ODD comb line n x 32 kHz in the capture
(max within +-250 Hz of nominal, one FFT of the whole capture, Hann), and the local floor (median within +-8 kHz).
Caleb 2026-12-04, for a with/without-capacitor ratio; same receiver, gain and tunes in both states."""
import sys, numpy as np
fn, R, fc, out = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
x = np.fromfile(fn, dtype=np.complex64); n = 1 << int(np.log2(len(x))); x = x[-n:]; w = np.hanning(n).astype(np.float32)
P = np.abs(np.fft.fftshift(np.fft.fft(x * w))) ** 2 / (w.sum() ** 2); f = np.fft.fftshift(np.fft.fftfreq(n, 1 / R)) + fc; df = R / n
rows = []
for k in range(int((fc - 0.40 * R) // 32000) + 1, int((fc + 0.40 * R) // 32000) + 1):
    if k % 2 == 0 or k < 1: continue
    f0 = k * 32000.0
    if abs(f0 - fc) < 40e3: continue
    i = int(round((f0 - f[0]) / df)); h = int(250 / df); g = int(8000 / df)
    rows.append((f0, 10 * np.log10(P[i - h:i + h + 1].max() + 1e-30), 10 * np.log10(np.median(P[i - g:i + g + 1]) + 1e-30)))
a = np.array(rows); np.save(out, a); s = a[:, 1] - a[:, 2]
print("  %.1f MHz: %d odd lines, median level %.1f dBFS, median %.1f dB over the local floor, lines under 15 dB: %d" % (fc / 1e6, len(a), np.median(a[:, 1]), np.median(s), (s < 15).sum()))
