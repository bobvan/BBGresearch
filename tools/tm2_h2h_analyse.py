#!/usr/bin/env python3
"""tm2_h2h_analyse.py CSV -- per receiver: phase of the PPS rising edge in the receiver's time base,
its scatter, its QUANTIZATION (distinct values, the grid they sit on), and TDEV; then the
between-receiver difference, second by second, which removes the shared PPS source's own noise."""
import csv, math, sys
from collections import Counter, defaultdict
import numpy as np

def tdev(x, taus):
    """TDEV from time-error samples x (ns) at 1 s spacing, overlapping, for tau in samples."""
    x = np.asarray(x, float); out = {}
    for n in taus:
        if 3 * n > len(x):
            break
        # modified Allan variance via second differences of n-averaged phase, then TDEV = tau*MDEV/sqrt(3)
        c = np.cumsum(np.r_[0, x]); N = len(x)
        s = []
        for j in range(0, N - 3 * n + 1):
            a = (c[j+n] - c[j]) / n; b = (c[j+2*n] - c[j+n]) / n; d = (c[j+3*n] - c[j+2*n]) / n
            s.append(d - 2 * b + a)
        s = np.asarray(s)
        out[n] = math.sqrt(np.mean(s**2) / 6.0)
    return out

def grid(vals):
    """Which grid step the distinct values sit on: for each candidate q, the fraction of values within
    10 % of q of a multiple of q, after removing the best offset.  Coarse scan, then report the top."""
    v = np.asarray(sorted(set(vals)), float)
    if len(v) < 4:
        return None
    best = []
    for q in np.arange(1.0, 40.01, 0.01):
        ph = np.exp(2j * np.pi * v / q)
        R = abs(ph.mean())                     # 1 = every value on one grid of step q
        best.append((R, q))
    best.sort(reverse=True)
    return best[:5]

def main(path):
    rows = defaultdict(dict)
    for r in csv.DictReader(open(path)):
        fl = int(r["flags"])
        if not (fl & 0x80) or not (fl & 0x40):    # new rising edge, time valid
            continue
        ns = int(r["towMsR"]) * 1_000_000 + int(r["towSubMsR"])
        sec = int(r["towMsR"]) // 1000; ph = ns - sec * 1_000_000_000
        if ph > 500_000_000: ph -= 1_000_000_000
        if abs(ph) > 2_000_000:                    # a stray edge (two seen 12-03, edge count 0): not this PPS
            continue
        rows[r["rx"]][(int(r["wnR"]), sec)] = (ph, int(r["accEst_ns"]), (fl >> 3) & 3)
    for rx, d in rows.items():
        ks = sorted(d); ph = np.array([d[k][0] for k in ks], float)
        gaps = sum(1 for a, b in zip(ks, ks[1:]) if b[1] - a[1] != 1)
        cnt = Counter(int(p) for p in ph)
        print(f"== {rx}: {len(ph)} edges, {gaps} gaps, timebase {set(v[2] for v in d.values())}, accEst {Counter(v[1] for v in d.values()).most_common(3)}")
        print(f"   phase mean {ph.mean():+.2f} ns  sd {ph.std():.2f} ns  p-p {ph.max()-ph.min():.0f} ns  successive-diff sd {np.diff(ph).std():.2f} ns")
        print(f"   distinct values: {len(cnt)}; most common: {cnt.most_common(8)}")
        g = grid(list(cnt.elements()))
        if g:
            print("   grid fit (R, step ns): " + "  ".join(f"({R:.3f}, {q:.2f})" for R, q in g))
        u = np.array(sorted(cnt)); dd = np.diff(u)
        print(f"   gaps between adjacent distinct values (ns): {Counter(int(x) for x in dd).most_common(6)}")
        t = tdev(ph - ph.mean(), [1, 2, 4, 8, 16, 32, 64, 128, 256])
        print("   TDEV (ns): " + "  ".join(f"{k}s {v:.2f}" for k, v in t.items()))
        # THE LATCH QUANTIZATION (2026-12-03): TIM-TM2 reports to 1 ns but latches EXTINT on an internal clock of period
        # T, and carries no qErr.  With the latch phase stepping by an arbitrary fraction of T each second, the error is
        # flat (uniform) noise of width T, not Gaussian.  Remove the slow wander (21 s moving mean), then a kurtosis near
        # 1.8 says uniform and sd*sqrt(12) estimates T.  A missed second is filled with the mean and excluded.
        sx = np.array([d.get(k2, (np.nan,))[0] for k2 in [(ks[0][0], s) for s in range(ks[0][1], ks[-1][1] + 1)]], float)
        ok = ~np.isnan(sx); xf = np.where(ok, sx, np.nanmean(sx))
        hp = xf - np.convolve(xf, np.ones(21) / 21, mode="same"); hp = hp[10:-10][ok[10:-10]]
        sd = hp.std(); ku = np.mean((hp - hp.mean())**4) / sd**4
        print(f"   latch: high-passed sd {sd:.2f} ns, kurtosis {ku:.2f} (Gaussian 3.0; a pure latch reads 1.91 after this filter), width if uniform {sd*12**0.5/0.975:.1f} ns (sd*sqrt12/0.975, the filter corrected)")
    names = list(rows)
    if len(names) == 2:
        a, b = names; common = sorted(set(rows[a]) & set(rows[b]))
        dif = np.array([rows[a][k][0] - rows[b][k][0] for k in common], float)
        print(f"== {a} minus {b}: {len(dif)} common seconds; mean {dif.mean():+.2f} ns sd {dif.std():.2f} ns p-p {dif.max()-dif.min():.0f} ns")
        t = tdev(dif - dif.mean(), [1, 2, 4, 8, 16, 32, 64, 128, 256])
        print("   TDEV (ns): " + "  ".join(f"{k}s {v:.2f}" for k, v in t.items()))

if __name__ == "__main__":
    main(sys.argv[1])
