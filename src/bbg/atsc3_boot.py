#!/usr/bin/env python3
"""ATSC 3.0 bootstrap symbol 0 as a TIMING MARK: the reference sequence, the band limit and the correlation detector.
Lifted verbatim (functions bootstrap_sym0_A, L1_pn, find_bootstraps, bandlimit) from NOTES/atsc3-decode/atsc3_preamble.py
(Survey, 2026-11-11; sha256 cf9d7ffa...), which also decodes L1-Basic; the mark arm needs none of the L1 decode, so only
the bootstrap part is versioned here.  A/321: symbol 0 is a 2048-point IFFT of a Zadoff-Chu (root 137, length 1499)
times a PN (seed 0x019D), at 6.144 MS/s, with a 520-sample cyclic prefix in front (not used by the detector: it
correlates on the 2048-sample A part and refines the peak parabolically).  Bootstrap period here: P = 2218/9 ms (RF12's
configuration, MEASURED: one line through 363 frames over 85 min to 0.29 ns)."""
import numpy as np
from fractions import Fraction
from scipy.signal import oaconvolve, firwin

FS_BS = 6.144e6
P_RF12 = Fraction(2218, 9000)                       # s, exact


def L1_pn(seed, n):
    s, out = seed, []
    for _ in range(n):
        o = s & 1; out.append(o)
        fb = bin(s & 0xC003).count("1") & 1
        s = (s >> 1) | (fb << 15)
    return np.array(out)


def bootstrap_sym0_A():
    nh = 749; k = np.arange(1499)
    z = np.exp(-1j * np.pi * 137 * k * (k + 1) / 1499)
    pn = 1 - 2 * L1_pn(0x019D, 2 * nh + 2)
    S = np.zeros(2048, complex)
    for kk in range(-nh, nh + 1):
        if kk == 0: continue
        S[kk % 2048] = z[kk + nh] * pn[nh + kk if kk < 0 else nh - kk]
    return np.fft.ifft(S)


A0 = bootstrap_sym0_A()
EA = float(np.sum(np.abs(A0) ** 2))


def bandlimit(x, fs, edge=2.94e6):
    """keep the channel's occupied +-2.92 MHz only: a strong CW at +3.000 MHz (210.000 MHz, 67 dB over the median bin on the
    X310 capture of 2026-11-11) otherwise dominates every lag correlation."""
    h = firwin(1201, edge, fs=fs, window=("kaiser", 10.0))
    return oaconvolve(x, h.astype(np.float32), mode="same").astype(np.complex64)


MAX_CAND = 20000                     # candidate cap in find_bootstraps: 3000-sample spacing keeps at most 2048 of them per 6.144 M samples


def find_bootstraps(x6144, thr=100):
    """(position of the A-part start in samples, sub-sample refined; quality = peak over the median of the normalized
    correlation), one per bootstrap, >= 3000 samples apart."""
    c = np.abs(oaconvolve(x6144, np.conj(A0[::-1]), mode="valid")) ** 2
    e = np.cumsum(np.concatenate([[0], np.abs(x6144) ** 2]))
    rho = c / np.maximum((e[2048:] - e[:-2048]) * EA, 1e-12)
    med = np.median(rho); pk = []
    # a dead segment (all zeros: a stalled receiver, a test file) has med == 0, so EVERY sample passes thr * med and the
    # spacing loop below runs over millions of candidates for hours (found by the memory-gate test, 12-18): no floor, no marks.
    # And cap the candidates at the strongest MAX_CAND: a real segment has at most ~5 bootstraps per second
    if not np.isfinite(med) or med <= 0: return []
    cand = np.flatnonzero(rho >= thr * med); cand = cand[np.argsort(-rho[cand])][:MAX_CAND]
    for i in cand:
        if all(abs(i - j) >= 3000 for j in pk): pk.append(int(i))
    out = []
    for p in sorted(pk):                              # parabolic sub-sample refinement of the A-part start
        if 0 < p < len(c) - 1:
            y0, y1, y2 = float(c[p - 1]), float(c[p]), float(c[p + 1])
            d = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2) if (y0 - 2 * y1 + y2) else 0.0
            out.append((p + d, float(rho[p] / med)))
    return out


def sym0_with_cp():
    """Symbol 0 as emitted: 520-sample cyclic prefix + the 2048 A part (unit average power); for synthesis in selftests."""
    A = A0 / np.sqrt(np.mean(np.abs(A0) ** 2))
    return np.concatenate([A[-520:], A]).astype(np.complex64)
