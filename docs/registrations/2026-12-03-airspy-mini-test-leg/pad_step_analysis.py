#!/usr/bin/env python3
"""Pad-step analysis for the Airspy Mini on the test leg (Caleb, 2026-12-03).  Reads saved int16 IQ files only.
  pad_step_analysis.py FILE.iq TUNE_HZ RATE_HZ
LINE LEVEL (for 30.5 MHz): the comb's lines at the odd harmonics of 32,000 Hz (64 kHz apart at HF).  PSD from 2^18-point
Hann segments; for each harmonic n (odd) whose line is more than 60 kHz from the tune and not within 30 kHz of the
receiver's own spurs (+2.504, +2.600, +2.608 MHz baseband at 6 MS/s), the maximum within +-1 kHz of n x 32,000 Hz.
Reported: the median over those lines, in dB re the 16-bit full scale, and the floor (median of all bins).
DETECTION (all tunes): resample 6 -> 2.4 MS/s, tools/combverify.verify(declared 32,000); "SEEN" = best is 32 or 64 kHz
AND it beats each of 12.5, 25, 50 and 100 kHz by at least 6 dB (8 and 16 kHz are submultiples and are not rivals)."""
import sys, os, math, numpy as np
from scipy.signal import resample_poly
sys.path.insert(0, os.path.expanduser("~/git/BBGresearch-caleb/tools")); import combverify as C
FS = 32768.0; SPURS = (2.504e6, 2.600e6, 2.608e6)
def load(fn): r = np.fromfile(fn, np.int16)[2 * 65536:].astype(np.float32); return (r[0::2] + 1j * r[1::2]).astype(np.complex64)
def lines(x, tune, rate, nfft=1 << 18):
    w = np.hanning(nfft); acc = np.zeros(nfft); k = 0
    for i in range(0, len(x) - nfft + 1, nfft): acc += np.abs(np.fft.fftshift(np.fft.fft((x[i:i + nfft] - x.mean()) * w))) ** 2; k += 1
    p = 10 * np.log10(acc / k / np.sum(w) ** 2 / FS ** 2 + 1e-30); f = np.fft.fftshift(np.fft.fftfreq(nfft, 1 / rate))
    out = []
    for n in range(int((tune - 0.45 * rate) // 32000) + 1, int((tune + 0.45 * rate) // 32000) + 1):
        if n % 2 == 0: continue
        b = n * 32000.0 - tune
        if abs(b) < 60e3 or any(abs(b - s) < 30e3 for s in SPURS): continue
        m = np.abs(f - b) <= 1000; out.append(float(p[m].max()))
    return float(np.median(out)), len(out), float(np.median(p))
def detect(x):
    y = resample_poly(x, 2, 5).astype(np.complex64); rows, best, dec, ok = C.verify(y, 2.4e6, 32000.0); d = dict(rows)
    riv = max(d[c] for c in (12500.0, 25000.0, 50000.0, 100000.0)); seen = best[0] in (32000.0, 64000.0) and best[1] - riv >= 6.0
    return seen, best[0], best[1] - riv, d
if __name__ == "__main__":
    fn, tune, rate = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]); x = load(fn)
    ln, nl, fl = lines(x, tune, rate); seen, b, m, d = detect(x)
    print("%7.1f MHz: comb lines median %.1f dBFS over %d lines, floor %.1f dBFS/bin; detection %s (best %g kHz, margin %+.1f dB over the unrelated spacings) | %s"
          % (tune / 1e6, ln, nl, fl, "SEEN" if seen else "not seen", b / 1e3, m, " ".join("%g:%+.1f" % (c / 1e3, s) for c, s in sorted(d.items()))))
