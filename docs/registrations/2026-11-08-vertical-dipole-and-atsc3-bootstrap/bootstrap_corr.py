#!/usr/bin/env python3
"""ATSC 3.0 bootstrap symbol-0 correlation (REGISTRATION-bootstrap 642c1cea + AMENDMENT-1).
usage: bootstrap_corr.py FILE.u8 [root]   (BBG1 u8 IQ at 2.4 MS/s, tuned to the channel centre)"""
import sys, json
import numpy as np
from scipy.signal import oaconvolve

FS, NA, KMAX, KMIN, NZC = 2.4e6, 800, 330, 3, 1499
SEEDS = [0x019D, 0x00ED, 0x01E8, 0x00E8, 0x00FB, 0x0021, 0x0054, 0x00EC]
TAPS = 0xC003   # x^16 + x^15 + x^14 + x + 1 without the x^16 term, as bit positions 15,14,1,0


def bitrev16(v):
    return int(f"{v:016b}"[::-1], 2)


def pn(seed, conv, n):
    s, out = seed, []
    for _ in range(n):
        o = s & 1; out.append(o)
        if conv == "fib":
            fb = bin(s & TAPS).count("1") & 1
            s = (s >> 1) | (fb << 15)
        else:  # galois
            s >>= 1
            if o: s ^= (TAPS >> 1) | 0x8000
    return np.array(out)


def reference(root, seed, conv):
    nh = (NZC - 1) // 2
    k = np.arange(NZC)
    z = np.exp(-1j * np.pi * root * k * (k + 1) / NZC)
    c = pn(seed, conv, 2 * nh + 2)
    p = 1 - 2 * c
    S = np.zeros(NA, complex)                   # 800-point grid at 3 kHz, index k mod 800
    for kk in range(-KMAX, KMAX + 1):
        if abs(kk) < KMIN: continue
        idx = nh + kk if kk < 0 else nh - kk     # (n+1)*N_H + k for k<0, (n+1)*N_H - k for k>0, n = 0
        S[kk % NA] = z[kk + nh] * p[idx]
    return np.fft.ifft(S)


def detect(x, ref):
    h = np.conj(ref[::-1])
    num = np.abs(oaconvolve(x, h, mode="valid")) ** 2
    e = np.cumsum(np.concatenate([[0], np.abs(x) ** 2]))
    den = (e[NA:] - e[:-NA]) * np.sum(np.abs(ref) ** 2)
    rho = num / np.maximum(den, 1e-12)
    med = np.median(rho); thr = 20 * med
    sep = int(0.010 * FS); peaks = []
    cand = np.flatnonzero(rho >= thr)
    for i in cand[np.argsort(-rho[cand])]:
        if all(abs(i - j) >= sep for j in peaks): peaks.append(int(i))
    peaks.sort()
    det, period = False, None
    if len(peaks) >= 5:
        d = np.diff(peaks); base = int(d.min())
        mult = d / base
        if np.all(np.abs(d - np.round(mult) * base) <= 3 * np.round(mult)) and base > 0:
            det, period = True, base / FS
    return dict(n_peaks=len(peaks), max_rho_over_median=float(rho.max() / med), detect=det,
                period_s=period, first_peaks_s=[p / FS for p in peaks[:8]])


x = np.fromfile(sys.argv[1], np.uint8).astype(np.float32) - 127.5
x = (x[0::2] + 1j * x[1::2])[int(FS):].astype(np.complex64)
root = int(sys.argv[2]) if len(sys.argv) > 2 else 137
res = {}
for conv in ("fib", "galois"):
    for rev in (False, True):
        for i, sd in enumerate(SEEDS):
            r = detect(x, reference(root, bitrev16(sd) if rev else sd, conv).astype(np.complex64))
            res[f"{conv}{'-rev' if rev else ''}-minor{i}"] = r
            print(f"{conv:6} rev={rev!s:5} minor {i}: peaks {r['n_peaks']:4d} max/med {r['max_rho_over_median']:7.1f} "
                  f"detect {r['detect']} period {r['period_s']}", flush=True)
json.dump(res, open(sys.argv[1][:-3] + f"_bootstrap_root{root}.json", "w"), indent=1)
