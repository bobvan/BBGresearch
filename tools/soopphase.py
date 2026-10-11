"""soopphase -- Phase of each pn511 SigClock as seen at a GNSS-locked BBG clock: rate-predicted unwrap, then TDEV.
y is measured against the GNSS-locked PHC, so it is SoOP + path + receiver, with the oscillator removed.
Usage: soopphase.py <Host>-pn511.csv <tau0_s> <t0_unix> <t1_unix>   (the csv is /var/lib/bbgld/pn511-obs-v3.csv)
"""
import csv, math, sys, time
CELL = 15625.0
JUMP = 1500.0
BREAKS = []
RATE = {"19": 92.8, "24": 79.0, "33": 22.8}          # ns/s, y sign (2026-10-11 station-rate page)
def load(path, ch, t0, t1):
    out = []
    for r in csv.DictReader(open(path)):
        if r["channel"] != ch or r["detected"] != "1": continue
        t = float(r["t_session_start"])
        if t0 <= t < t1: out.append((t, float(r["y_ns"])))
    out.sort(); return out
def unwrap(obs, rate, gapmax):
    segs, cur = [], []
    for t, y in obs:
        if cur and t - cur[-1][0] > gapmax: segs.append(cur); cur = []
        if not cur: cur.append((t, y)); continue
        tp, up = cur[-1]
        d = y - (up + rate * (t - tp))
        d -= CELL * round(d / CELL)
        if abs(d) > JUMP: segs.append(cur); cur = [(t, y)]; BREAKS.append(t); continue
        cur.append((t, up + rate * (t - tp) + d))
    if cur: segs.append(cur)
    return segs
def detrend(seg):
    n = len(seg); mt = sum(t for t, _ in seg) / n; my = sum(y for _, y in seg) / n
    b = sum((t - mt) * (y - my) for t, y in seg) / sum((t - mt) ** 2 for t, _ in seg)
    return [(t, y - my - b * (t - mt)) for t, y in seg], b
def grid(seg, tau0):
    t0 = seg[0][0]; g = {}
    for t, x in seg:
        k = round((t - t0) / tau0)
        if abs((t - t0) - k * tau0) < tau0 * 0.4 and k not in g: g[k] = x
    n = max(g) + 1
    return [g.get(k) for k in range(n)]
def tdev(x, m):
    # TDEV(m*tau0) from overlapping second differences of m-averages; skip any window with a hole
    vals = []
    for j in range(len(x) - 3 * m + 1):
        w = x[j:j + 3 * m]
        thirds = [[v for v in w[i * m:(i + 1) * m] if v is not None] for i in range(3)]
        if any(len(q) < max(1, 0.75 * m) for q in thirds): continue     # a third may miss up to 25 % (MadHat's skipped sessions)
        a, b, c = (sum(q) / len(q) for q in thirds)
        vals.append((a - 2 * b + c) ** 2)
    if len(vals) < 4: return None, len(vals)
    return math.sqrt(sum(vals) / len(vals) / 6.0), len(vals)
if __name__ == "__main__":
    path, tau0, t0, t1 = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
    comb = {}
    for ch in ("19", "24", "33"):
        segs = [s for s in unwrap(load(path, ch, t0, t1), RATE[ch], 4 * tau0) if len(s) > 20]
        for s in segs:
            r, b = detrend(s); x = grid(r, tau0)
            for t, v in r: comb.setdefault(round(t), {})[ch] = v
            rms = math.sqrt(sum(v * v for _, v in r) / len(r))
            line = f"ch{ch} {time.strftime('%m-%d %H:%M', time.gmtime(s[0][0]))}Z {len(s):4d} obs {(s[-1][0]-s[0][0])/3600:5.1f} h  rate {b:+7.2f} ns/s  rms {rms:7.0f} ns  TDEV:"
            m = 1
            while 3 * m <= len(x):
                v, n = tdev(x, m)
                if v is not None: line += f"  {m*tau0:.0f}s {v:.0f}"
                m *= 2
            print(line)

    print("breaks (|step residual| > %.0f ns):" % JUMP, [time.strftime('%H:%MZ', time.gmtime(t)) for t in BREAKS])
    # combined: mean of the three arms' residuals per session, where all three are present
    keys = sorted(k for k, v in comb.items() if len(v) == 3)
    cs = [(k, sum(comb[k].values()) / 3) for k in keys]
    import itertools
    for a, b2 in (("19","24"),("19","33"),("24","33")):
        xa=[comb[k][a] for k in keys]; xb=[comb[k][b2] for k in keys]
        # correlation of first differences (removes slow structure)
        da=[q-p for p,q in zip(xa,xa[1:])]; db=[q-p for p,q in zip(xb,xb[1:])]
        ma=sum(da)/len(da); mb=sum(db)/len(db)
        c=sum((p-ma)*(q-mb) for p,q in zip(da,db))/math.sqrt(sum((p-ma)**2 for p in da)*sum((q-mb)**2 for q in db))
        print(f"corr of 1st diffs ch{a}/ch{b2}: {c:+.2f}  (n {len(da)})")
    if len(cs) > 20:
        segs2=[]; cur=[cs[0]]
        for p in cs[1:]:
            if p[0]-cur[-1][0] > 4*tau0: segs2.append(cur); cur=[p]
            else: cur.append(p)
        segs2.append(cur)
        for s2 in segs2:
            if len(s2) < 20: continue
            x = grid(s2, tau0); line=f"combined {len(s2)} sessions TDEV:"; m=1
            while 3*m <= len(x):
                v,n = tdev(x,m)
                if v is not None: line += f"  {m*tau0:.0f}s {v:.0f}"
                m*=2
            print(line)
