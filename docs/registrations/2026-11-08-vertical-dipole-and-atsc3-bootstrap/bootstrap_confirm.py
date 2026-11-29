#!/usr/bin/env python3
"""REGISTRATION-bootstrap AMENDMENT-2 (b3ca2a02): confirmatory test on V_tv207.
ONE reference: Fibonacci LFSR, seed 0x019D as printed (minor 0). Threshold 100 x median rho.
(B2) >= 5 peaks >= 100 x median, consecutive spacings integer multiples of one period within +-3 samples per multiple.
(B3) period 246.445 ms +- 0.01 ms.  (K3) root 138, same seed: no peak >= 100 x median.
usage: bootstrap_confirm.py FILE.u8"""
import sys, json, os
import numpy as np
from scipy.signal import oaconvolve
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bootstrap_corr.py")).read().split("x = np.fromfile")[0]
exec(src)                                   # reference(), FS, NA (the frozen d3dfa9c2 generator, unchanged)


def rho_of(x, ref):
    num = np.abs(oaconvolve(x, np.conj(ref[::-1]), mode="valid")) ** 2
    e = np.cumsum(np.concatenate([[0], np.abs(x) ** 2]))
    return num / np.maximum((e[NA:] - e[:-NA]) * np.sum(np.abs(ref) ** 2), 1e-12)


def peaks(rho, thr, sep):
    pk = []
    cand = np.flatnonzero(rho >= thr)
    for i in cand[np.argsort(-rho[cand])]:
        if all(abs(i - j) >= sep for j in pk): pk.append(int(i))
    return sorted(pk)


x = np.fromfile(sys.argv[1], np.uint8).astype(np.float32) - 127.5
x = (x[0::2] + 1j * x[1::2])[int(FS):].astype(np.complex64)
res = {}
for root, tag in ((137, "test"), (138, "K3")):
    r = rho_of(x, reference(root, 0x019D, "fib").astype(np.complex64)); med = np.median(r)
    pk = peaks(r, 100 * med, int(0.010 * FS))
    d = np.diff(pk) if len(pk) > 1 else np.array([])
    out = dict(n_peaks=len(pk), max_over_median=float(r.max() / med))
    if tag == "test":
        ok = False; period = None
        if len(pk) >= 5:
            base = d.min(); m = np.round(d / base)
            ok = bool(np.all(np.abs(d - m * base) <= 3 * m)); period = float(base / FS)
        out.update(B2=ok, period_ms=None if period is None else period * 1e3,
                   B3=(period is not None and abs(period * 1e3 - 246.445) <= 0.01),
                   spacings_unique=sorted(set(d.tolist()))[:6], peak_rho_over_median=[float(r[i] / med) for i in pk[:5]])
    else:
        out.update(K3_clean=len(pk) == 0)
    res[tag] = out
print(json.dumps(res, indent=1))
