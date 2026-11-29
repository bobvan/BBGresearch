#!/usr/bin/env python3
"""Part 3 (AMENDMENT-1, DEVIATIONS): VOR CGT 114.200 MHz, tuned 114.250 (carrier at -50 kHz), 240 kS/s.
usage: part3_vor.py H.u8 [V.u8]
Level: carrier peak over the local median (2-100 kHz from the peak) at ~1 Hz RBW (2^18-point FFT segments, i.e.
0.92 Hz), per minute, median over the record. (V4) H - V >= +6 dB.
Timing (H only, descriptive): carrier phase at 10 Hz from a narrow filter on the carrier (mix to DC at the measured
offset, 50 Hz low-pass by 24000-sample block means), detrended for a linear frequency, standard TDEV at 0.1/1/10/30 s.
BBG1 on its own crystal: a BOUND on receiver + transmitter + path."""
import sys, json
import numpy as np

FS, OFF = 240000, -50e3


def load(p):
    x = np.fromfile(p, np.uint8).astype(np.float32) - 127.5
    return (x[0::2] + 1j * x[1::2])[FS:]


def level(z):
    N = 2 ** 18; per = FS * 60; out = []; f0s = []
    win = np.hanning(N)
    for m in range(len(z) // per):
        seg = z[m * per:(m + 1) * per]
        ps = np.mean([np.abs(np.fft.fftshift(np.fft.fft(seg[k:k + N] * win))) ** 2
                      for k in range(0, len(seg) - N, N)], axis=0)
        f = np.fft.fftshift(np.fft.fftfreq(N, 1 / FS))
        sel = np.abs(f - OFF) <= 3e3
        i = np.flatnonzero(sel)[np.argmax(ps[sel])]
        ring = (np.abs(f - f[i]) >= 2e3) & (np.abs(f - f[i]) <= 100e3)
        out.append(float(10 * np.log10(ps[i] / np.median(ps[ring])))); f0s.append(float(f[i]))
    return float(np.median(out)), out, float(np.median(f0s))


def tdev_series(z, f0):
    n = np.arange(len(z)); y = z * np.exp(-2j * np.pi * f0 * n / FS)
    B = FS // 10; y = y[:len(y) // B * B].reshape(-1, B).mean(1)       # 10 Hz
    ph = np.unwrap(np.angle(y)); t = np.arange(len(ph)) / 10.0
    ph -= np.polyval(np.polyfit(t, ph, 1), t)
    x = ph / (2 * np.pi * (114.2e6))                                     # seconds
    out = {}
    for tau in (0.1, 1, 10, 30):
        m = int(round(tau * 10)); N = len(x)
        if N < 3 * m + 1: continue
        # standard TDEV via MDEV: tdev = tau * mdev / sqrt(3)
        s = np.cumsum(np.concatenate([[0], x]))
        xm = (s[m:] - s[:-m]) / m                                         # m-sample averages of x
        d = xm[2 * m:] - 2 * xm[m:-m] + xm[:-2 * m]
        out[str(tau)] = float(np.sqrt(np.mean(d ** 2) / 6))              # TDEV = sqrt(<(avg 2nd diff)^2>/6)
    return out


zH = load(sys.argv[1]); LH, perminH, f0 = level(zH)
res = dict(level_H_db=LH, per_minute_H=perminH, carrier_offset_Hz=f0 - OFF, tdev_H_s=tdev_series(zH, f0))
if len(sys.argv) > 2:
    LV, perminV, _ = level(load(sys.argv[2]))
    res.update(level_V_db=LV, per_minute_V=perminV, H_minus_V_db=LH - LV, V4=(LH - LV) >= 6.0)
print(json.dumps(res, indent=1))
