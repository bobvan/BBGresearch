"""xoadev -- ADEV of each host's free-running XO, read as the frequency the GNSS-locked EXTINT servo APPLIES (tau >> servo ~10 s)
plus the phase slope.  LOCKED rows only; observe-only windows are excluded by the mode filter (HOLDOVER).
Usage: xoadev.py <dir-of-extint-csvs> ...   (/var/lib/bbgld/extint-*.csv from each host)
"""
import glob, math, sys, csv
def series(d):
    pts = []
    for f in sorted(glob.glob(d + "/extint-*.csv")):
        for line in open(f):
            if line.startswith("#"): continue
            p = line.split(",")
            if len(p) < 17 or p[7] != "LOCKED" or p[3] != "1" or p[16] != "0" or abs(float(p[1])) > 300: continue
            pts.append((float(p[0]), float(p[4]), float(p[1])))
    return pts
def adev(pts, taus):
    # 1 s grid of y = applied + dphase/dt (ppb); break at holes > 2 s
    segs, cur = [], []
    for t, a, ph in pts:
        if cur and t - cur[-1][0] > 2.0: segs.append(cur); cur = []
        cur.append((t, a, ph))
    segs.append(cur)
    out = {}
    for tau in taus:
        acc, n = 0.0, 0
        for s in segs:
            if len(s) < 3 * tau: continue
            # phase of the XO alone, ns: integrate applied (ppb == ns/s) and remove the residual PHC phase
            x = [0.0]
            for (t0, a0, p0), (t1, a1, p1) in zip(s, s[1:]): x.append(x[-1] + a0 * (t1 - t0))
            x = [xi - s[i][2] for i, xi in enumerate(x)]
            for j in range(0, len(x) - 2 * tau, max(1, tau // 10)):
                d = x[j + 2 * tau] - 2 * x[j + tau] + x[j]; acc += d * d; n += 1
        if n > 5: out[tau] = (math.sqrt(acc / (2 * n)) / tau * 1e-9, n)
    return out, sum(len(s) for s in segs) / 3600
for h in sys.argv[1:]:
    o, hrs = adev(series(h), [10, 30, 100, 300, 1000, 3000])
    print(h, f"{hrs:.1f} h LOCKED:", "  ".join(f"{t}s {v:.1e}" for t, (v, n) in o.items()))
