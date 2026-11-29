#!/usr/bin/env python3
"""Tier-A NOAA common-view co-occurrence, per AMENDMENT-2 (b8c896da) as corrected by AMENDMENT-3 of c46608a2. usage: score_noaa_cv.py FOB0_DIR FOB1_DIR"""
import sys, os, glob, json
import numpy as np
CF_THR, MAXLAG, NULL_SHIFT = 0.60, 40, 200          # blocks of 50 ms: +-2 s search; +10 s null
ST = ("162.425", "162.550")


def load(d):
    out = []
    for j in sorted(glob.glob(os.path.join(d, "blocks", "*.json"))):
        m = json.load(open(j)); z = np.load(j[:-5] + ".npz")
        out.append((m["t_start"], {s: z[f"{s}_cf"] >= CF_THR for s in ST}))
    return out


def joint(a, b, L):
    if L >= 0: a2, b2 = a[L:], b[:len(a) - L]
    else: a2, b2 = a[:len(a) + L], b[-L:]
    n = min(len(a2), len(b2)); return a2[:n], b2[:n]


A, B = load(sys.argv[1]), load(sys.argv[2])
pairs = []
for ta, xa in A:
    tb, xb = min(B, key=lambda r: abs(r[0] - ta)); pairs.append((ta, tb, xa, xb))
res = {}
for aligner, tested in ((ST[0], ST[1]), (ST[1], ST[0])):
    co = n = ca = cb = 0; co_null = n_null = ca_n = cb_n = 0; lags = []
    for ta, tb, xa, xb in pairs:
        L0 = int(round((tb - ta) / 0.05))              # AMENDMENT-3: centre on the host-time start difference
        best = max(range(L0 - MAXLAG, L0 + MAXLAG + 1), key=lambda L: np.sum(np.logical_and(*joint(xa[aligner], xb[aligner], L))))
        lags.append(best)
        u, v = joint(xa[tested], xb[tested], best); co += np.sum(u & v); n += len(u); ca += u.sum(); cb += v.sum()
        u, v = joint(xa[tested], xb[tested], best + NULL_SHIFT); co_null += np.sum(u & v); n_null += len(u); ca_n += u.sum(); cb_n += v.sum()
    fa, fb, fco = ca / n, cb / n, co / n
    ratio = fco / (fa * fb) if fa * fb > 0 else None
    null = (co_null / n_null) / ((ca_n / n_null) * (cb_n / n_null)) if ca_n and cb_n else None
    res[f"align {aligner} -> test {tested}"] = dict(pairs=len(pairs), blocks=int(n), fA=round(fa, 4), fB=round(fb, 4),
        f_joint=round(fco, 4), ratio_to_independence=round(ratio, 2) if ratio else None,
        C1_pass=bool(ratio and ratio >= 3), null_shift_10s_ratio=round(null, 2) if null else None,
        lags_blocks=lags, lags_minus_L0=[l - int(round((tb - ta) / 0.05)) for l, (ta, tb, _, _) in zip(lags, pairs)], piece_start_offsets_s=[round(tb - ta, 3) for ta, tb, _, _ in pairs])
print(json.dumps(res, indent=1))
