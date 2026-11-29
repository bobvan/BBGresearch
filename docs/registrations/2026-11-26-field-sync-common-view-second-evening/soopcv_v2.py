"""soopcv -- Common-view (MadHat - NewHat) pn511 phase per channel: the transmitter's clock cancels; what is left is the
two receivers + watermarks + GNSS-locked PHCs.  Observe-only windows (+15 min re-acquire) excluded.
Usage: soopcv.py <tau0_s> <t0_unix> <t1_unix>, run where MadHat-pn511.csv and NewHat-pn511.csv sit.
The observe-only windows in W are the 2026-10-11 gt campaign's (~/bbg-tt/campaign.jsonl).
"""
import sys, time, math
from soopphase import load, unwrap, detrend, grid, tdev, RATE
W = []   # AMENDMENT 1: no observe-only windows this evening; both hosts LOCKED throughout
W = [(time.mktime(time.strptime(s, "%Y-%m-%d %H:%M:%S")) - time.timezone, d) for _, s, d in W]
def bad(t): return any(a - 60 <= t <= a + d + 900 for a, d in W)
tau0, t0, t1 = float(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3])
RATE.update({"19": 93.76, "24": -10.29, "33": 22.69}); ARMS = ("24", "33")   # AMENDMENT 1: the X310 rates of 11-25/26; two arms
allcv = {}
for ch in ("19", "24", "33"):
    u = {}
    for h in ("MadHat", "NewHat"):
        obs = [(t, y) for t, y in load(f"{h}-pn511.csv", ch, t0, t1) if not bad(t)]
        for si, s in enumerate(unwrap(obs, RATE[ch], 4 * tau0)):
            for t, y in s: u.setdefault(round(t / tau0), {})[h] = (si, y, t)
    pairs = sorted((k, v["MadHat"], v["NewHat"]) for k, v in u.items() if len(v) == 2)
    segs, cur, key = [], [], None
    for k, a, b in pairs:
        kk = (a[0], b[0])
        if cur and (kk != key or k - cur[-1][0] > 4): segs.append(cur); cur = []
        key = kk; cur.append((k, a[1] - b[1] - RATE[ch] * (a[2] - b[2])))
    if cur: segs.append(cur)
    for s in segs:
        if len(s) < 20: continue
        r, b = detrend([(k * tau0, d) for k, d in s])
        r2 = [v for _, v in r]; med = sorted(r2)[len(r2) // 2]
        rms = math.sqrt(sum(v * v for v in r2) / len(r2))
        for t, v in r: allcv.setdefault(t, {})[ch] = v
        x = grid(r, tau0); line = f"ch{ch} cv {time.strftime('%m-%d %H:%M', time.gmtime(s[0][0]*tau0))}Z {len(s):4d} pairs {(s[-1][0]-s[0][0])*tau0/3600:5.1f} h slope {b:+.3f} ns/s rms {rms:5.0f} TDEV:"
        m = 1
        while 3 * m <= len(x):
            v, n = tdev(x, m)
            if v is not None: line += f"  {m*tau0:.0f}s {v:.0f}"
            m *= 2
        print(line)
keys = sorted(k for k, v in allcv.items() if all(a in v for a in ARMS))
cs = [(k, sum(v2 for a, v2 in allcv[k].items() if a in ARMS) / len(ARMS)) for k in keys]
segs, cur = [], []
for p in cs:
    if cur and p[0] - cur[-1][0] > 4 * tau0: segs.append(cur); cur = []
    cur.append(p)
segs.append(cur)
for s in segs:
    if len(s) < 20: continue
    x = grid(s, tau0); line = f"{len(ARMS)}-arm mean ({'+'.join(ARMS)}) cv {len(s)} sessions TDEV:"; m = 1
    while 3 * m <= len(x):
        v, n = tdev(x, m)
        if v is not None: line += f"  {m*tau0:.0f}s {v:.0f}"
        m *= 2
    print(line)
