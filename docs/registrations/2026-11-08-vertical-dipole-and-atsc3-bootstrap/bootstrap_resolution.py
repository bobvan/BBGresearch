#!/usr/bin/env python3
"""REGISTRATION-bootstrap-resolution: one-shot arrival scatter of the ATSC 3.0 bootstrap within a capture.
usage: bootstrap_resolution.py FILE.u8 [...]"""
import sys, json, os
import numpy as np
from scipy.signal import oaconvolve
here = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(here, "bootstrap_corr.py")).read().split("x = np.fromfile")[0])

ref = reference(137, 0x019D, "fib").astype(np.complex64)
out = {}
for f in sys.argv[1:]:
    x = np.fromfile(f, np.uint8).astype(np.float32) - 127.5
    x = (x[0::2] + 1j * x[1::2])[int(FS):].astype(np.complex64)
    c2 = np.abs(oaconvolve(x, np.conj(ref[::-1]), mode="valid")) ** 2
    e = np.cumsum(np.concatenate([[0], np.abs(x) ** 2]))
    rho = c2 / np.maximum((e[NA:] - e[:-NA]) * np.sum(np.abs(ref) ** 2), 1e-12)
    med = np.median(rho); sep = int(0.010 * FS)
    cand = np.flatnonzero(rho >= 100 * med); pk = []
    for i in cand[np.argsort(-rho[cand])]:
        if all(abs(i - j) >= sep for j in pk): pk.append(int(i))
    pk = sorted(p for p in pk if 0 < p < len(c2) - 1)
    t = []
    for p in pk:
        y0, y1, y2 = float(c2[p - 1]), float(c2[p]), float(c2[p + 1])   # float64: float32 quantizes lags ~7e7 to 4-8 samples
        den = y0 - 2 * y1 + y2
        t.append(float(p) + (0.5 * (y0 - y2) / den if den != 0 else 0.0))
    t = np.array(t, dtype=np.float64) / FS
    period0 = np.median(np.diff(t)); k = np.round((t - t[0]) / period0)
    A = np.vstack([np.ones_like(k), k]).T
    coef, *_ = np.linalg.lstsq(A, t, rcond=None); r = (t - A @ coef) * 1e9
    out[os.path.basename(f)] = dict(n=len(t), sd_ns=float(np.std(r, ddof=2)),
                                    mad_sd_ns=float(1.4826 * np.median(np.abs(r - np.median(r)))),
                                    period_ms=float(coef[1] * 1e3), max_abs_resid_ns=float(np.max(np.abs(r))))
print(json.dumps(out, indent=1))
