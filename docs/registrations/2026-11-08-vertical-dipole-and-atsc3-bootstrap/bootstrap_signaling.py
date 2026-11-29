#!/usr/bin/env python3
"""REGISTRATION-bootstrap-signaling (ad67f0c8): decode A/321 bootstrap symbols 1-3 (minor version 0).
usage: bootstrap_signaling.py FILE.u8 [...]"""
import sys, json, os
import numpy as np
from scipy.signal import oaconvolve
from collections import Counter
here = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(here, "bootstrap_corr.py")).read().split("x = np.fromfile")[0])   # FS, NA, KMAX, KMIN, NZC, pn, reference

NH = (NZC - 1) // 2
ZC = np.exp(-1j * np.pi * 137 * np.arange(NZC) * (np.arange(NZC) + 1) / NZC)
PN = 1 - 2 * pn(0x019D, "fib", 5 * NH + 10)
KS = np.array([k for k in range(-KMAX, KMAX + 1) if abs(k) >= KMIN])


def symvals(n):
    """subcarrier values s~_n(k) for k in KS (sign of the last-symbol inversion irrelevant to |corr|)."""
    idx = np.where(KS < 0, (n + 1) * NH + KS, (n + 1) * NH - KS)
    return ZC[KS + NH] * PN[idx]


S = [symvals(n) for n in range(4)]


def shift_est(seg, n, sign):
    """continuous shift s (units of 6.144 MS/s samples) maximising |sum Y(k) conj(S(k)) e^{-sign j 2pi k s/2048}|."""
    Y = np.fft.fft(seg)[KS % NA]
    Z = Y * np.conj(S[n])
    B = np.zeros(2048, complex); B[KS % 2048] = Z
    c = np.abs(np.fft.fft(B) if sign > 0 else np.fft.ifft(B) * 2048)   # fft: sum Z e^{-j2pi kM/2048}
    m = int(np.argmax(c)); y0, y1, y2 = c[(m - 1) % 2048], c[m], c[(m + 1) % 2048]
    d = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2) if (y0 - 2 * y1 + y2) != 0 else 0.0
    return (m + d) % 2048, float(y1 / (np.median(c) + 1e-12))


def bits_from_rel(Mt, nb=8):
    m = [(Mt >> i) & 1 for i in range(11)]          # m0..m10
    b = []
    for j in range(nb):                             # m_{10-j} = XOR b0..bj  ->  bj = m_{10-j} xor m_{11-j}
        b.append(m[10 - j] ^ (m[11 - j] if j > 0 else 0))
    low_ok = (Mt & 0b111) == 0b100
    return b, low_ok


ref0 = reference(137, 0x019D, "fib").astype(np.complex64)
out = {}
for f in sys.argv[1:]:
    x = np.fromfile(f, np.uint8).astype(np.float32) - 127.5
    x = (x[0::2] + 1j * x[1::2])[int(FS):].astype(np.complex128)
    c2 = np.abs(oaconvolve(x.astype(np.complex64), np.conj(ref0[::-1]), mode="valid")) ** 2
    e = np.cumsum(np.concatenate([[0], np.abs(x) ** 2]))
    rho = c2 / np.maximum((e[NA:] - e[:-NA]) * np.sum(np.abs(ref0) ** 2), 1e-12)
    med = np.median(rho); cand = np.flatnonzero(rho >= 100 * med); pk = []
    for i in cand[np.argsort(-rho[cand])]:
        if all(abs(i - j) >= 24000 for j in pk): pk.append(int(i))
    pk = sorted(p for p in pk if p + 4 * 1200 + 1000 < len(x))
    for sign in (+1, -1):
        rows = []
        for p0 in pk:
            s0, q0 = shift_est(x[p0:p0 + NA], 0, sign)
            M = [0.0]; qs = [q0]
            for n in (1, 2, 3):
                w = p0 + 1200 * n + 197
                sn, qn = shift_est(x[w:w + NA], n, sign)
                M.append((sn - s0 - sign * 0.32) % 2048); qs.append(qn)
            Mi = [int(round(v)) % 2048 for v in M]
            rel = [(Mi[n] - Mi[n - 1]) % 2048 for n in (1, 2, 3)]
            dec = [bits_from_rel(r) for r in rel]
            rows.append(dict(rel=rel, low_ok=[d[1] for d in dec], bits=["".join(map(str, d[0])) for d in dec],
                             q=[round(v, 1) for v in qs], frac=[round(v - round(v), 2) for v in M[1:]]))
        okfrac = np.mean([all(r["low_ok"]) for r in rows]) if rows else 0
        key = f"{os.path.basename(f)} sign{sign:+d}"
        summ = dict(n=len(rows), S1_fraction_all_low_bits_100=float(okfrac))
        if okfrac > 0:
            good = [r for r in rows if all(r["low_ok"])]
            for i, name in enumerate(("sym1", "sym2", "sym3")):
                summ[name + "_bits_mode"] = Counter(r["bits"][i] for r in good).most_common(3)
        summ["first_rows"] = rows[:3]
        out[key] = summ
print(json.dumps(out, indent=1, default=str))
